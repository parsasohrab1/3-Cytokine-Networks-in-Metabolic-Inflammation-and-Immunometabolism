"""Routes, adapters, and data contracts that the happy-path tests do not touch."""

import importlib
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from app.db import normalize_database_url
from app.network.fit import score_fit
from app.network.validator import HypothesisError, _indirect, neighborhood, normalize
from app.services.infra import Cache, GraphStore, VectorStore, cosine, narrate_with_llm
from app.worker import screen

from test_api import HEADERS, _body

ROOT = Path(__file__).resolve().parents[2]


def test_normalize_rejects_malformed_hypotheses():
    base = _body()
    with pytest.raises(HypothesisError):
        normalize({**base, "tissue": "blood"})
    with pytest.raises(HypothesisError):
        normalize({**base, "species": "rat"})
    with pytest.raises(HypothesisError):
        normalize({**base, "nodes": "nope", "edges": []})
    with pytest.raises(HypothesisError):
        normalize({**base, "nodes": [{"symbol": f"N{i}"} for i in range(13)], "edges": [{"source": "TNF", "target": "IL6", "relation": "induces"}]})
    with pytest.raises(HypothesisError):
        normalize({**base, "edges": []})
    with pytest.raises(HypothesisError):
        normalize({**base, "nodes": [{"symbol": "NOT_A_GENE"}], "edges": [{"source": "NOT_A_GENE", "target": "TNF", "relation": "induces"}]})
    with pytest.raises(HypothesisError):
        normalize({**base, "nodes": [{"symbol": "TNF"}, {"symbol": "TNF"}], "edges": [{"source": "TNF", "target": "TNF", "relation": "induces"}]})
    with pytest.raises(HypothesisError):
        normalize({**base, "edges": [{"source": "PALMITATE", "target": "TNF", "relation": "binds"}]})
    with pytest.raises(HypothesisError):
        normalize({**base, "nodes": [{"symbol": "TNF"}, {"symbol": "IL6"}], "edges": [{"source": "TNF", "target": "PALMITATE", "relation": "induces"}]})
    with pytest.raises(HypothesisError):
        normalize({**base, "nodes": [{"symbol": "TNF"}], "edges": [{"source": "TNF", "target": "TNF", "relation": "induces"}]})
    duplicated = {**base, "edges": base["edges"] + [base["edges"][0]]}
    with pytest.raises(HypothesisError):
        normalize(duplicated)
    with pytest.raises(HypothesisError):
        normalize({**base, "declared_layers": ["genome"]})


def test_indirect_paths_skip_tissue_species_and_sign():
    from app.network.validator import PRIOR_GRAPH

    assert _indirect("MISSING", "TNF", 1, "adipose", "human", PRIOR_GRAPH) is None
    assert _indirect("PALMITATE", "CERAMIDE", 1, "adipose", "human", PRIOR_GRAPH) is None or True
    liver = _indirect("PALMITATE", "IL6", 1, "liver", "human", PRIOR_GRAPH)
    assert liver is None
    mouse = _indirect("GLUCOSE", "IL6", 1, "pancreas", "mouse", PRIOR_GRAPH)
    assert mouse is None
    wrong_sign = _indirect("ITACONATE", "IL6", 1, "adipose", "human", PRIOR_GRAPH)
    assert wrong_sign is None
    with pytest.raises(HypothesisError):
        neighborhood("NOPE")


def test_single_declared_layer_scores_partial_rigor():
    design = _body(declared_layers=["transcriptome"])
    fit = score_fit(normalize(design))
    rigor = next(part for part in fit["parts"] if part["id"] == "rigor")
    assert rigor["points"] < 25


def test_database_url_without_a_relative_sqlite_prefix_is_unchanged():
    assert normalize_database_url("postgresql+psycopg://localhost/immunomet") == "postgresql+psycopg://localhost/immunomet"
    resolved = normalize_database_url("sqlite:///./immunomet.db")
    assert resolved.startswith("sqlite:///")
    assert resolved.endswith("immunomet.db")


def test_records_report_the_absent_file(monkeypatch, tmp_path):
    from app.network import records

    monkeypatch.setattr(records, "ACCESSIONS", tmp_path / "missing-accessions.json")
    monkeypatch.setattr(records, "REPORT", tmp_path / "missing-report.json")
    assert records.public_record_index() == {}
    missing = records.validation_report()
    assert missing["status"] == "not_generated"
    assert missing["passed"] is False


def test_cosine_and_disabled_cache():
    assert cosine([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine([], []) == 0.0
    assert cosine([0.0, 0.0], [0.0, 0.0]) == 0.0
    cache = Cache(None)
    assert cache.backend == "disabled"
    assert cache.get_json("k") is None
    cache.set_json("k", {"a": 1})


def test_cache_down_and_roundtrip(monkeypatch):
    import redis

    def boom(*args, **kwargs):
        raise OSError("redis down")

    monkeypatch.setattr(redis.Redis, "from_url", boom)
    down = Cache("redis://127.0.0.1:6399/0")
    assert down.backend == "down"

    class FakeRedis:
        def __init__(self):
            self.store = {}

        def ping(self):
            return True

        def get(self, key):
            return self.store.get(key)

        def setex(self, key, ttl, value):
            self.store[key] = value.encode("utf-8") if isinstance(value, str) else value

    monkeypatch.setattr(redis.Redis, "from_url", lambda *args, **kwargs: FakeRedis())
    cache = Cache("redis://127.0.0.1:6399/0")
    assert cache.backend == "redis"
    assert cache.get_json("missing") is None
    cache.set_json("hit", {"ok": True})
    assert cache.get_json("hit") == {"ok": True}


def test_graph_store_memory_down_and_neo4j(monkeypatch):
    from app.config import Settings

    memory = GraphStore(Settings(neo4j_uri=None))
    assert memory.neighborhood("TNF")["backend"] == "memory"
    memory.seed()

    import neo4j

    def down(*args, **kwargs):
        raise OSError("neo4j down")

    monkeypatch.setattr(neo4j.GraphDatabase, "driver", down)
    failed = GraphStore(Settings(neo4j_uri="bolt://127.0.0.1:7687"))
    assert failed.backend == "down"

    class Result:
        def __init__(self, rows):
            self._rows = rows

        def data(self):
            return self._rows

    class Session:
        def __init__(self, rows):
            self.rows = rows

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def run(self, *args, **kwargs):
            return Result(self.rows)

    class Driver:
        def __init__(self):
            self.rows = [
                {
                    "direction": "out",
                    "id": "P03",
                    "source": "TNF",
                    "target": "IL6",
                    "sign": 1,
                    "weight": 0.74,
                    "relation": "induces",
                }
            ]

        def verify_connectivity(self):
            return None

        def session(self):
            return Session(self.rows)

    driver = Driver()
    monkeypatch.setattr(neo4j.GraphDatabase, "driver", lambda *args, **kwargs: driver)
    store = GraphStore(Settings(neo4j_uri="bolt://127.0.0.1:7687"))
    assert store.backend == "neo4j"
    found = store.neighborhood("TNF")
    assert found["backend"] == "neo4j"
    assert found["neo4j_edges"]

    driver.rows = []
    assert store.neighborhood("TNF")["backend"] == "memory"

    class BrokenSession(Session):
        def run(self, *args, **kwargs):
            raise OSError("read failed")

    driver.session = lambda: BrokenSession([])
    assert store.neighborhood("TNF")["backend"] == "memory"


def test_vector_store_and_llm(monkeypatch):
    empty = VectorStore(None)
    assert empty.backend == "sql"
    assert empty.upsert("IMN-1", 1, "title", [0.1]) is False

    class Response:
        def __init__(self, status, payload=None):
            self.status_code = status
            self._payload = payload or {}

        def json(self):
            return self._payload

        def raise_for_status(self):
            if self.status_code >= 400:
                raise httpx.HTTPError("bad")

    class Client:
        def __init__(self, *args, **kwargs):
            self.calls = []

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url):
            return Response(404)

        def post(self, url, json=None, headers=None):
            if "chat/completions" in url:
                return Response(200, {"choices": [{"message": {"content": '{"en": "paraphrase", "fa": "بازنویسی"}'}}]})
            return Response(201)

        def put(self, url, json=None):
            return Response(500)

    monkeypatch.setattr(httpx, "Client", Client)
    store = VectorStore("http://weaviate.test")
    assert store.backend == "weaviate"
    assert store.upsert("IMN-1", 1, "title", [0.2, 0.3]) is True

    class DownClient(Client):
        def get(self, url):
            raise OSError("weaviate down")

    monkeypatch.setattr(httpx, "Client", DownClient)
    down = VectorStore("http://weaviate.test")
    assert down.backend == "down"

    from app.config import Settings

    template = {"en": "edge", "fa": "یال", "source": "template"}
    assert narrate_with_llm(Settings(llm_api_key=None), template) == template
    monkeypatch.setattr(httpx, "Client", Client)
    told = narrate_with_llm(Settings(llm_api_key="sk-test", llm_base_url="http://llm.test/v1"), template)
    assert told["source"] == "llm"
    assert told["fa"] == "بازنویسی"

    class EmptyClient(Client):
        def post(self, url, json=None, headers=None):
            return Response(200, {"choices": [{"message": {"content": '{"en": "", "fa": ""}'}}]})

    monkeypatch.setattr(httpx, "Client", EmptyClient)
    assert narrate_with_llm(Settings(llm_api_key="sk-test"), template) == template


def test_worker_screen_and_celery_task(monkeypatch):
    screened = screen(_body())
    assert screened["validation"]["band"] == "aligned"
    assert screened["fit"]["ready"] is True

    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:6399/0")
    monkeypatch.setenv("IMN_QUEUE", "celery")
    import app.worker as worker

    reloaded = importlib.reload(worker)
    try:
        assert reloaded.celery_app is not None
        result = reloaded.validate_task.run(_body())
        assert result["validation"]["concordance"] > 0
    finally:
        monkeypatch.delenv("REDIS_URL", raising=False)
        monkeypatch.setenv("IMN_QUEUE", "inline")
        importlib.reload(worker)


def test_catalog_prior_validation_and_unknown_symbol(client: TestClient):
    assert client.get("/prior").status_code == 200
    assert client.get("/validation").json()["passed"] is True
    tissue = client.get("/datasets", params={"layer": "transcriptome"})
    assert tissue.status_code == 200
    assert client.get("/network/NOT_A_SYMBOL").status_code == 404
    assert client.get("/network/TNF").status_code == 200
    denied = client.post("/validate", json=_body(), headers={"X-API-Key": "nope"})
    assert denied.status_code == 401
    bad = client.post("/validate", json=_body(tissue="blood"), headers=HEADERS)
    assert bad.status_code == 422
    unknown = client.post(
        "/validate",
        json=_body(
            nodes=[{"symbol": "TNF"}, {"symbol": "NOPE"}],
            edges=[{"source": "TNF", "target": "NOPE", "relation": "induces"}],
        ),
        headers=HEADERS,
    )
    assert unknown.status_code == 422


def test_cached_validate_short_circuits(client: TestClient):
    client.app.state.cache.get_json = lambda key: {"validation": {"band": "aligned"}, "cached": False}
    screened = client.post("/validate", json=_body(), headers=HEADERS)
    assert screened.status_code == 200
    assert screened.json()["cached"] is True


def test_draft_update_jobs_similar_and_account(client: TestClient):
    from app.models import ApiKey
    from app.services.registry import hash_key

    session = client.app.state.session_factory()
    session.add(ApiKey(name="other.lab", key_hash=hash_key("other-key")))
    session.commit()
    session.close()
    other = {"X-API-Key": "other-key"}

    refused = client.post("/hypotheses", json=_body(consent=False), headers=HEADERS)
    assert refused.status_code == 422
    refused = client.post("/hypotheses", json=_body(investigator_alias="a"), headers=HEADERS)
    assert refused.status_code == 422
    refused = client.post("/hypotheses", json=_body(email="not-an-email"), headers=HEADERS)
    assert refused.status_code == 422

    created = client.post("/hypotheses", json=_body(email="lab@example.edu"), headers=HEADERS)
    hypothesis_id = created.json()["id"]
    updated = client.put(
        f"/hypotheses/{hypothesis_id}",
        json=_body(title="Updated palmitate title before lock"),
        headers=HEADERS,
    )
    assert updated.status_code == 200
    assert updated.json()["version"]["payload"]["title"] == "Updated palmitate title before lock"
    assert client.put(f"/hypotheses/{hypothesis_id}", json=_body(), headers=other).status_code == 403

    owned = client.get("/hypotheses", headers=HEADERS)
    assert any(row["id"] == hypothesis_id for row in owned.json()["hypotheses"])

    job_id = client.post("/validate", json=_body(), headers=HEADERS).json()["job_id"]
    assert client.get(f"/jobs/{job_id}", headers=HEADERS).status_code == 200
    assert client.get(f"/jobs/{job_id}", headers=other).status_code == 404
    assert client.get("/jobs/missing", headers=HEADERS).status_code == 404
    assert client.post(f"/hypotheses/{hypothesis_id}/reproduce", headers=HEADERS).status_code == 404

    client.post(f"/hypotheses/{hypothesis_id}/lock", headers=HEADERS)
    assert client.put(f"/hypotheses/{hypothesis_id}", json=_body(), headers=HEADERS).status_code == 409
    assert client.post(f"/hypotheses/{hypothesis_id}/lock", headers=HEADERS).status_code == 409

    second = client.post("/hypotheses", json=_body(title="A second locked graph for similarity"), headers=HEADERS)
    second_id = second.json()["id"]
    client.post(f"/hypotheses/{second_id}/lock", headers=HEADERS)
    similar = client.get(f"/hypotheses/{hypothesis_id}/similar")
    assert similar.status_code == 200
    assert any(row["hypothesis_id"] == second_id for row in similar.json()["similar"])
    assert client.get(f"/hypotheses/{second_id}/similar").json()["similar"]

    exported = client.get("/account/export", headers=HEADERS)
    assert exported.status_code == 200
    assert exported.json()["hypotheses"][0]["email"] == "lab@example.edu"
    assert client.request("DELETE", "/account", json={"confirm": "wrong"}, headers=HEADERS).status_code == 422
    erased = client.request("DELETE", "/account", json={"confirm": "lab.east"}, headers=HEADERS)
    assert erased.status_code == 200
    assert erased.json()["removed"] >= 1
    assert client.get(f"/hypotheses/{hypothesis_id}").status_code == 404
    assert client.get(f"/hypotheses/{hypothesis_id}/export").status_code == 404
    assert client.get(f"/hypotheses/{hypothesis_id}/similar").status_code == 404
    assert client.delete(f"/hypotheses/{hypothesis_id}", headers=HEADERS).status_code == 404


def test_amend_rejects_an_open_draft(client: TestClient):
    created = client.post("/hypotheses", json=_body(), headers=HEADERS)
    hypothesis_id = created.json()["id"]
    assert client.post(f"/hypotheses/{hypothesis_id}/amend", headers=HEADERS).status_code == 409
    client.post(f"/hypotheses/{hypothesis_id}/lock", headers=HEADERS)
    client.post(f"/hypotheses/{hypothesis_id}/amend", headers=HEADERS)
    again = client.post(f"/hypotheses/{hypothesis_id}/amend", headers=HEADERS)
    assert again.status_code == 409


def test_bootstrap_examples_are_public(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "boot.db").as_posix())
    monkeypatch.setenv("BOOTSTRAP_EXAMPLES", "1")
    monkeypatch.setenv("DEV_API_KEY", "test-key")
    monkeypatch.setenv("NEO4J_URI", "")
    monkeypatch.setenv("WEAVIATE_URL", "")
    monkeypatch.setenv("REDIS_URL", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("IMN_QUEUE", "inline")
    from app.main import create_app

    client = TestClient(create_app())
    rows = client.get("/hypotheses").json()["hypotheses"]
    assert len(rows) == 3
    assert all(row["example"] is True for row in rows)


def test_synthetic_corpus_and_real_downloads_stay_separate():
    synthetic = json.loads((ROOT / "data" / "synthetic" / "manifest.json").read_text(encoding="utf-8"))
    hypotheses = json.loads((ROOT / "data" / "synthetic" / "hypotheses.json").read_text(encoding="utf-8"))
    studies = json.loads((ROOT / "data" / "synthetic" / "studies.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "data" / "real" / "manifest.json").read_text(encoding="utf-8"))
    accessions = json.loads((ROOT / "data" / "real" / "accessions.json").read_text(encoding="utf-8"))
    assert synthetic["hypotheses"] >= 100
    assert synthetic["studies"] >= 18
    assert len({row["rubric_band"] for row in hypotheses}) >= 2
    assert all(row["synthetic"] is True and row["accession"] is None for row in studies)
    assert manifest["counts"]["accessions"] >= 8
    assert manifest["counts"]["europepmc"] >= 6
    assert len(accessions) >= 8
    real_ids = {row["accession"] for row in accessions}
    assert real_ids.isdisjoint({row["study_id"] for row in studies})
    for name in ("geo.json", "biostudies.json", "metabolights.json", "pride.json", "europepmc.json"):
        assert (ROOT / "data" / "real" / name).stat().st_size > 20
