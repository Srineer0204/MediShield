"""HTTPX contract checks and Streamlit interactions with synthetic releases."""

import json
from pathlib import Path

import httpx
import pytest
from streamlit.testing.v1 import AppTest

from dashboard.client import ApiError, ClinicalAPI, InvalidQuery
from dashboard.components import SUPPRESSED
from dashboard.research import FEATURED, HBA1C

APP = Path(__file__).resolve().parents[1] / "dashboard" / "app.py"


def test_operator_only_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MEDISHIELD_API_URL", "http://localhost:8111/")
    calls = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, str(request.url), json.loads(request.content)))
        return httpx.Response(200, json={"suppressed": False, "count": 123})

    api = ClinicalAPI(httpx.MockTransport(handle))
    assert api.query(HBA1C).count == 123
    assert calls == [("POST", "http://localhost:8111/api/v1/research/query", HBA1C)]
    with pytest.raises(ApiError):
        api.get("http://example.invalid/private")


@pytest.mark.parametrize("status,payload", [
    (503, {"error": "internal-payload"}), (500, {"error": "internal-payload"}),
    (422, {"error": "internal-payload"}), (200, {"suppressed": True, "count": 123}),
    (200, {"suppressed": False, "count": None}),
    (200, {"suppressed": False, "count": -1}),
    (200, {"suppressed": False, "count": 0}),
    (200, {"suppressed": False, "count": 1}),
    (200, {"suppressed": False, "count": 9}),
    (200, {"suppressed": False, "count": "internal-payload"}),
    (200, {"suppressed": True, "count": None, "internal-payload": "extra"}),
])
def test_failure_is_sanitized(status: int, payload: dict) -> None:
    api = ClinicalAPI(httpx.MockTransport(lambda req: httpx.Response(status, json=payload)))
    with pytest.raises(ApiError) as error:
        api.query(HBA1C)
    assert "internal-payload" not in str(error.value)
    assert not isinstance(error.value, InvalidQuery)


@pytest.mark.parametrize("failure", [httpx.ReadTimeout, httpx.ConnectError])
def test_offline(failure: type[httpx.HTTPError]) -> None:
    def interrupted(request: httpx.Request) -> httpx.Response:
        raise failure("internal-payload")

    with pytest.raises(ApiError) as error:
        ClinicalAPI(httpx.MockTransport(interrupted)).get("health")
    assert "internal-payload" not in str(error.value)


@pytest.fixture
def workspace(monkeypatch: pytest.MonkeyPatch) -> tuple[AppTest, list]:
    queries = []

    def respond(transport, request: httpx.Request) -> httpx.Response:
        route = request.url.path.removeprefix("/api/v1/")
        if route == "research/query":
            body = json.loads(request.content)
            queries.append(body)
            if body.get("operator") == "!=":
                return httpx.Response(422, json={"error": "Invalid request."})
            return httpx.Response(200, json={"suppressed": True, "count": None})
        data = {
            "health": {"application": "ok", "database": "available"},
            "research/featured": {"suppressed": False, "count": 123},
            "research/options": {
                "generic_names": ["metformin"], "medication_codes": ["100"],
                "diagnosis_codes": [FEATURED["diagnosis"]],
                "observation_units": {HBA1C["observation"]: "%", "other": "g/L"},
                "operators": [">", "<"],
            },
            "overview": {"patient_range": None, "clinical_domains": ["patients"]},
            "pipeline/summary": [],
            "privacy/policy": {"safeguards": ["Aggregate only"], "limitations": ["Linkage risk"]},
        }
        return httpx.Response(200, json=data[route])

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    return AppTest.from_file(str(APP), default_timeout=15).run(), queries


def click(app: AppTest, label: str) -> None:
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception
    assert not app.error


def markup(app: AppTest) -> str:
    return " ".join(element.body for element in app.get("html"))


def test_dynamic_overview_and_suppressed_chart(workspace: tuple) -> None:
    app, queries = workspace
    assert not app.exception
    assert ">123<" in markup(app)
    assert markup(app).count(SUPPRESSED) == 3
    assert not any("ms-chart" in element.body and "<section" in element.body
                   for element in app.get("html"))
    assert len(queries) == 3


def test_independent_overview_requests(workspace: tuple, monkeypatch: pytest.MonkeyPatch) -> None:
    app, queries = workspace
    queries.clear()
    original = ClinicalAPI.get

    def fail_featured(self, route):
        if route == "research/featured":
            raise ApiError("Unavailable")
        return original(self, route)

    monkeypatch.setattr(ClinicalAPI, "get", fail_featured)
    app.run()
    assert app.error and not app.exception
    assert len(queries) == 3
    assert markup(app).count(SUPPRESSED) == 3


def test_lab_explicit_runs_invalidation_and_reset(workspace: tuple) -> None:
    app, queries = workspace
    queries.clear()
    click(app, "Open Research Lab")
    assert not queries
    click(app, "Run Query")
    assert queries == [FEATURED]
    assert SUPPRESSED in markup(app)
    app.number_input[0].set_value(21).run()
    assert app.selectbox[0].value == "Custom query"
    assert app.number_input[0].value == 21
    assert SUPPRESSED not in markup(app)
    assert len(queries) == 1
    app.selectbox[0].select("Metformin").run()
    assert app.selectbox[0].value == "Metformin"
    click(app, "Run Query")
    assert queries[-1] == {"generic_name": "metformin"}
    click(app, "Reset")
    click(app, "Run Query")
    assert app.warning
    assert SUPPRESSED not in markup(app)
    assert len(queries) == 2


def test_operational_pages_and_invalid_request(workspace: tuple) -> None:
    app, queries = workspace
    click(app, "Data Pipeline")
    assert app.info
    click(app, "Privacy Center")
    assert app.warning
    assert any(item.value == "Linkage risk" for item in app.warning)
    assert any("Aggregate only" in item.value for item in app.markdown)
    assert any(item.value == "Privacy Risk Simulator" for item in app.subheader)
    click(app, "Validation")
    assert not app.success
    app.radio[0].set_value(app.radio[0].options[1]).run()
    click(app, "Send invalid request")
    assert "422" in app.success[0].value
    assert queries[-1]["operator"] == "!="
    click(app, "Documentation")


def test_custom_medication_and_missing_threshold(workspace: tuple) -> None:
    app, queries = workspace
    queries.clear()
    click(app, "Research Lab")
    app.radio[0].set_value(app.radio[0].options[1]).run()
    app.selectbox[2].select("100").run()
    app.selectbox[3].select("other").run()
    assert not app.exception
    click(app, "Run Query")
    assert not queries
    assert app.warning
    app.number_input[-1].set_value(12.0).run()
    click(app, "Run Query")
    assert queries[-1]["unit"] == "g/L"
    assert queries[-1]["medication_code"] == "100"
    assert "generic_name" not in queries[-1]
    click(app, "Privacy Center")
    click(app, "Research Lab")
    assert SUPPRESSED not in markup(app)


def test_no_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(*args):
        raise httpx.ConnectError("internal-payload")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unavailable)
    app = AppTest.from_file(str(APP), default_timeout=15).run()
    assert not app.exception
    assert app.error
    assert "internal-payload" not in str(app.error[0].value)
    assert "Unavailable" in markup(app)

