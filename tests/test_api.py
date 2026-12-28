"""HTTP contract tests with synthetic protected snapshots only."""

import json
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient
from test_research import snapshot

from medishield import api

ROOT = "/api/v1"
INVALID = {"error": "Invalid request."}


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    path = tmp_path / "private-snapshot.duckdb"
    snapshot(path)
    with duckdb.connect(str(path)) as db:
        db.execute("""
            CREATE OR REPLACE TABLE ingestion_stats AS
                SELECT source_file, 11 AS source_count, 10 AS staged_count, 1 AS rejected_count
                FROM unnest(['patients.csv','conditions.csv','medications.csv','observations.csv'])
                     AS sources(source_file);
            CREATE OR REPLACE TABLE normalization_stats AS
                SELECT source_file, staged_count, 9 AS retained_count, 1 AS rejected_count
                FROM ingestion_stats;
            INSERT INTO rejection_audit VALUES (123456);
        """)
    return TestClient(api.create_app(path))


def test_health_overview_and_pipeline(client: TestClient) -> None:
    assert client.get(ROOT + "/health").json() == {"application": "ok", "database": "available"}
    assert client.get(ROOT + "/overview").json() == {
        "patient_range": "10-99",
        "clinical_domains": ["patients", "conditions", "medications", "observations"],
    }
    assert client.get(ROOT + "/pipeline/summary").json() == [
        {"dataset": name, "ingestion_reconciled": True, "normalization_reconciled": True,
         "retained_record_range": None}
        for name in ("conditions", "medications", "observations", "patients")
    ]


def test_docs_options_policy_and_no_cors(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert len(client.get("/openapi.json").json()["paths"]) == 7
    response = client.get(ROOT + "/research/options", headers={"Origin": "https://example.org"})
    assert "access-control-allow-origin" not in response.headers
    assert "metformin" in response.json()["generic_names"]
    assert response.json()["observation_units"]["4548-4"] == "%"
    assert response.json()["operators"] == list(api.OPERATORS)
    assert client.get(ROOT + "/privacy/policy").json()["limitations"]


@pytest.mark.parametrize("size", [0, 1, 9, 10, 11])
def test_release_contract(size: int) -> None:
    payload = api.release_patient_count(size)
    assert api.ReleasedCount(**payload).model_dump() == payload
    with pytest.raises(ValueError):
        api.ReleasedCount(suppressed=True, count=size)
    if size < 10:
        with pytest.raises(ValueError):
            api.ReleasedCount(suppressed=False, count=size)


@pytest.mark.parametrize("size", [0, 1, 9, 10, 11])
def test_same_release_across_endpoints(tmp_path: Path, size: int) -> None:
    path = tmp_path / "snapshot.duckdb"
    snapshot(path, size)
    client = TestClient(api.create_app(path))
    featured = client.get(ROOT + "/research/featured")
    custom = client.post(ROOT + "/research/query", json={
        "diagnosis": "44054006", "generic_name": "metformin", "minimum_age": 18,
        "observation": "4548-4", "threshold": 5.7, "operator": ">",
        "unit": "%", "after_first_start": True,
    })
    assert featured.status_code == custom.status_code == 200
    assert featured.content == custom.content
    assert featured.json() == {"suppressed": size < 10, "count": None if size < 10 else size}
    assert featured.headers["cache-control"] == "no-store"
    if size < 10:
        assert client.get(ROOT + "/overview").json()["patient_range"] is None


@pytest.mark.parametrize("filters", [
    {"diagnosis": "44054006"}, {"generic_name": "metformin"},
    {"observation": "4548-4", "operator": ">", "threshold": 5.7, "unit": "%"},
])
def test_public_filters(client: TestClient, filters: dict) -> None:
    response = client.post(ROOT + "/research/query", json=filters)
    assert response.json() == {"suppressed": False, "count": 10}


@pytest.mark.parametrize("payload", [
    {}, {"diagnosis": "1 OR 1=1"}, {"sql": "SELECT private_value"},
    {"diagnosis": "44054006", "database": "private-snapshot.duckdb"},
    {"diagnosis": 123}, {"minimum_age": 18}, {"observation": "4548-4", "unit": "mg/dL"},
    {"generic_name": "metformin", "medication_code": "1"},
    {"observation": "4548-4", "operator": "> 0 OR 1=", "threshold": 5, "unit": "%"},
    {"generic_name": "metformin", "after_first_start": "false"},
    {"observation": "4548-4", "operator": ">", "threshold": True, "unit": "%"},
])
def test_reject_invalid_filters(payload: dict) -> None:
    client = TestClient(api.create_app())
    response = client.post(ROOT + "/research/query", json=payload)
    assert response.status_code == 422
    assert response.json() == INVALID


def test_bad_json_and_query_params(client: TestClient) -> None:
    for data in ['{"private":', '{"diagnosis":"1","threshold":NaN}']:
        response = client.post(ROOT + "/research/query", content=data,
                               headers={"Content-Type": "application/json"})
        assert response.status_code == 422
        assert response.json() == INVALID
    assert client.get(ROOT + "/health?database=private").json() == INVALID


def test_no_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "private-snapshot.duckdb"
    monkeypatch.setenv("MEDISHIELD_DATABASE", str(path))
    client = TestClient(api.create_app())
    for route in ("health", "overview", "pipeline/summary", "research/featured"):
        response = client.get(f"{ROOT}/{route}")
        assert response.status_code == 503
        assert response.json() == {"error": "Protected database unavailable."}
    assert not path.exists()


def test_internal_errors(client: TestClient, monkeypatch: pytest.MonkeyPatch, caplog) -> None:
    def fail(*args):
        raise RuntimeError("private-snapshot.duckdb SELECT private_value")

    monkeypatch.setattr(api, "run_query", fail)
    response = client.post(ROOT + "/research/query", json={"diagnosis": "44054006"})
    assert response.status_code == 500
    assert response.json() == {"error": "Internal service error."}
    assert "private" not in caplog.text


def test_public_response_surface(client: TestClient) -> None:
    docs = client.get("/openapi.json").json()
    for route, methods in docs["paths"].items():
        if "get" in methods:
            response = client.get(route)
            assert response.status_code == 200
            body = json.dumps(response.json()).lower()
            for marker in ("private-snapshot", "patient_token", "birthdate", "123456",
                           "record_number", "rejection_audit", "select ", "2000-03-01"):
                assert marker not in body
    assert client.get(ROOT + "/private-visit").status_code == 404
    assert client.post(ROOT + "/overview").status_code == 405
    assert client.get(ROOT + "/research/query").status_code == 405

