import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "t.db").as_posix())
    monkeypatch.setenv("BOOTSTRAP_EXAMPLES", "0")
    monkeypatch.setenv("DEV_API_KEY", "test-key")
    monkeypatch.setenv("NEO4J_URI", "")
    monkeypatch.setenv("WEAVIATE_URL", "")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("IMN_QUEUE", "inline")
    from app.main import create_app

    return TestClient(create_app())


HEADERS = {"X-API-Key": "test-key"}


def _body(**overrides):
    body = {
        "title": "Palmitate, TNF, and ceramide in human adipose",
        "tissue": "adipose",
        "species": "human",
        "contrast": "obese versus never-obese subcutaneous adipose",
        "hypothesis": "Palmitate raises both TNF and ceramide in obese subcutaneous adipose, and TNF connects to IL-6.",
        "analysis_plan": "Publish the edge table from immunomet-prior 1.0.0 beside the locked graph. Do not replace the lock with the score.",
        "primary_endpoint": "Direction of each cytokine–metabolite edge against the locked prior snapshot.",
        "declared_layers": ["transcriptome", "metabolome"],
        "nodes": [
            {"symbol": "PALMITATE", "x": 10, "y": 10},
            {"symbol": "TNF", "x": 20, "y": 10},
            {"symbol": "CERAMIDE", "x": 20, "y": 40},
            {"symbol": "IL6", "x": 40, "y": 10},
        ],
        "edges": [
            {"source": "PALMITATE", "target": "TNF", "relation": "induces"},
            {"source": "PALMITATE", "target": "CERAMIDE", "relation": "induces"},
            {"source": "TNF", "target": "IL6", "relation": "induces"},
        ],
        "investigator_alias": "lab.east",
        "institution": "East Bench",
        "consent": True,
    }
    body.update(overrides)
    return body


def test_health_catalog_and_benchmark(client: TestClient):
    health = client.get("/health")
    assert health.status_code == 200
    services = health.json()["services"]
    assert services["neo4j"] == "memory"
    assert services["queue"] == "inline"
    assert services["llm"] == "template"

    catalog = client.get("/catalog")
    assert catalog.status_code == 200
    assert any(node["symbol"] == "PALMITATE" for node in catalog.json()["nodes"])

    benchmark = client.get("/benchmark")
    assert benchmark.status_code == 200
    assert benchmark.json()["passes_acceptance"] is True

    datasets = client.get("/datasets", params={"tissue": "adipose", "layer": "metabolome"})
    accessions = [row["accession"] for row in datasets.json()["datasets"]]
    assert "MTBLS1051" in accessions
    assert "MTBLS653" not in accessions


def test_validate_register_lock_reproduce_and_erase(client: TestClient):
    denied = client.post("/validate", json=_body())
    assert denied.status_code == 401

    screened = client.post("/validate", json=_body(), headers=HEADERS)
    assert screened.status_code == 200
    screen = screened.json()
    assert screen["validation"]["band"] == "aligned"
    assert screen["fit"]["ready"] is True
    assert screen["job_id"]

    created = client.post("/hypotheses", json=_body(), headers=HEADERS)
    assert created.status_code == 201
    hypothesis_id = created.json()["id"]
    assert hypothesis_id.startswith("IMN-")

    hidden = client.get(f"/hypotheses/{hypothesis_id}")
    assert hidden.status_code == 404

    locked = client.post(f"/hypotheses/{hypothesis_id}/lock", headers=HEADERS)
    assert locked.status_code == 200
    body = locked.json()
    assert body["status"] == "preregistered"
    digest = body["version"]["content_hash"]
    assert digest and len(digest) == 64

    public = client.get(f"/hypotheses/{hypothesis_id}")
    assert public.status_code == 200
    assert public.json()["version"]["content_hash"] == digest

    exported = client.get(f"/hypotheses/{hypothesis_id}/export")
    assert exported.status_code == 200
    assert digest in exported.json()["citation"]
    assert "email" not in exported.json()

    reproduced = client.post(f"/hypotheses/{hypothesis_id}/reproduce")
    assert reproduced.status_code == 200
    assert reproduced.json()["reproducible"] is True

    amended = client.post(f"/hypotheses/{hypothesis_id}/amend", headers=HEADERS)
    assert amended.status_code == 200
    versions = amended.json()["versions"]
    assert [item["version"] for item in versions] == [1, 2]
    assert versions[0]["state"] == "locked"
    assert versions[1]["state"] == "draft"
    assert versions[0]["content_hash"] == digest

    erased = client.delete(f"/hypotheses/{hypothesis_id}", headers=HEADERS)
    assert erased.status_code == 200
    assert client.get(f"/hypotheses/{hypothesis_id}").status_code == 404


def test_draft_cannot_lock_without_scope(client: TestClient):
    created = client.post("/hypotheses", json=_body(declared_layers=[], hypothesis="too short"), headers=HEADERS)
    assert created.status_code == 201
    hypothesis_id = created.json()["id"]
    locked = client.post(f"/hypotheses/{hypothesis_id}/lock", headers=HEADERS)
    assert locked.status_code == 422


def test_publisher_counts_a_locked_record(client: TestClient):
    created = client.post("/hypotheses", json=_body(), headers=HEADERS)
    hypothesis_id = created.json()["id"]
    client.post(f"/hypotheses/{hypothesis_id}/lock", headers=HEADERS)
    board = client.get("/publisher").json()
    assert board["locked"] == 1
    assert board["by_tissue"]["adipose"] == 1
    kpi = client.get("/kpi").json()
    assert kpi["prospective"]["target_preregistrations_6_months"] == 50
    assert kpi["prospective"]["locked_non_example"] == 1
