"""The fictional calculator runs without a clinical service or snapshot."""

import duckdb
import httpx
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.client import ClinicalAPI
from dashboard.simulator import difference


@pytest.mark.parametrize("broad,nested", [(24, 25), (10, 9), (0, 0), (11, -1)])
def test_invalid_comparison(broad: int, nested: int) -> None:
    with pytest.raises(ValueError):
        difference(broad, nested)


@pytest.fixture
def simulator(monkeypatch: pytest.MonkeyPatch) -> AppTest:
    def forbidden(*args, **kwargs):
        pytest.fail("Simulator attempted external access")

    for target, name in [(ClinicalAPI, "get"), (ClinicalAPI, "query"),
                         (httpx.Client, "send"), (duckdb, "connect"), (duckdb, "execute")]:
        monkeypatch.setattr(target, name, forbidden)
    return AppTest.from_string(
        "from dashboard.simulator import privacy_simulator\nprivacy_simulator()"
    ).run()


def test_fictional_boundaries(simulator: AppTest) -> None:
    for count in range(12):
        simulator.number_input[0].set_value(count).run()
        assert not simulator.exception
        expected = "Suppressed" if count < 10 else f"Released · {count}"
        assert any(expected in item.value for item in simulator.markdown)


def test_nested_bounds_and_status(simulator: AppTest) -> None:
    for broad, nested, status in [(25, 24, "Small group revealed"), (25, 15, "Larger difference"),
                                  (25, 16, "Small group revealed"), (10, 10, "Equal groups")]:
        simulator.number_input[1].set_value(broad).run()
        if broad > 10:
            simulator.number_input[2].set_value(nested).run()
        assert not simulator.exception
        assert simulator.number_input[2].value == nested
        assert any(status in item.value for item in simulator.markdown)
        assert any(f"{broad} − {nested} = {broad - nested}" in m.value for m in simulator.markdown)
