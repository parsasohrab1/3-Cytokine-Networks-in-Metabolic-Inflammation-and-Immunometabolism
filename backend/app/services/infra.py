"""Optional Redis, Neo4j, Weaviate, and an OpenAI-compatible paraphrase."""

from __future__ import annotations

import logging
import math
import uuid

import httpx

from app.config import Settings
from app.network.catalog import PRIOR
from app.network.validator import neighborhood

log = logging.getLogger("immunomet.infra")


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class Cache:
    def __init__(self, url: str | None):
        self.url = url
        self.backend = "disabled"
        self._client = None
        if not url:
            return
        try:
            import redis

            client = redis.Redis.from_url(url, socket_connect_timeout=0.6, socket_timeout=0.6)
            client.ping()
            self._client = client
            self.backend = "redis"
        except Exception as exc:  # noqa: BLE001
            log.info("redis unavailable: %s", exc)
            self.backend = "down"

    def get_json(self, key: str):
        if self._client is None:
            return None
        import json

        raw = self._client.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    def set_json(self, key: str, value, ttl: int = 3600) -> None:
        if self._client is None:
            return
        import json

        self._client.setex(key, ttl, json.dumps(value))


class GraphStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.backend = "memory"
        self._driver = None
        if not settings.neo4j_uri:
            return
        try:
            from neo4j import GraphDatabase

            driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
                connection_timeout=2,
            )
            driver.verify_connectivity()
            self._driver = driver
            self.backend = "neo4j"
            self.seed()
        except Exception as exc:  # noqa: BLE001
            log.info("neo4j unavailable: %s", exc)
            self.backend = "down"

    def seed(self) -> None:
        if self._driver is None:
            return
        with self._driver.session() as session:
            for edge in PRIOR:
                session.run(
                    """
                    MERGE (a:Factor {symbol: $source})
                    MERGE (b:Factor {symbol: $target})
                    MERGE (a)-[r:PRIOR {id: $id}]->(b)
                    SET r.sign = $sign, r.weight = $weight, r.relation = $relation,
                        r.tissues = $tissues, r.species = $species
                    """,
                    source=edge["source"],
                    target=edge["target"],
                    id=edge["id"],
                    sign=edge["sign"],
                    weight=edge["weight"],
                    relation=edge["relation"],
                    tissues=",".join(edge["tissues"]),
                    species=",".join(edge["species"]),
                )

    def neighborhood(self, symbol: str) -> dict:
        local = neighborhood(symbol)
        local["backend"] = "memory"
        if self._driver is None:
            return local
        try:
            with self._driver.session() as session:
                rows = session.run(
                    """
                    MATCH (a:Factor {symbol: $symbol})-[r:PRIOR]->(b:Factor)
                    RETURN 'out' AS direction, r.id AS id, a.symbol AS source, b.symbol AS target,
                           r.sign AS sign, r.weight AS weight, r.relation AS relation
                    UNION
                    MATCH (a:Factor)-[r:PRIOR]->(b:Factor {symbol: $symbol})
                    RETURN 'in' AS direction, r.id AS id, a.symbol AS source, b.symbol AS target,
                           r.sign AS sign, r.weight AS weight, r.relation AS relation
                    """,
                    symbol=symbol,
                ).data()
            if not rows:
                return local
            local["backend"] = "neo4j"
            local["neo4j_edges"] = rows
            return local
        except Exception as exc:  # noqa: BLE001
            log.info("neo4j read failed: %s", exc)
            return local


class VectorStore:
    """SQL remains the similarity source. Weaviate receives a copy when it answers."""

    def __init__(self, url: str | None):
        self.url = url.rstrip("/") if url else None
        self.backend = "sql"
        if not self.url:
            return
        try:
            self.ensure_schema()
            self.backend = "weaviate"
        except Exception as exc:  # noqa: BLE001
            log.info("weaviate unavailable: %s", exc)
            self.backend = "down"

    def ensure_schema(self) -> None:
        schema = {
            "class": "NetworkHypothesis",
            "vectorizer": "none",
            "vectorIndexConfig": {"distance": "cosine"},
            "properties": [
                {"name": "hypothesisId", "dataType": ["text"]},
                {"name": "title", "dataType": ["text"]},
                {"name": "version", "dataType": ["int"]},
            ],
        }
        with httpx.Client(timeout=2.0) as client:
            found = client.get(f"{self.url}/v1/schema/NetworkHypothesis")
            if found.status_code == 404:
                created = client.post(f"{self.url}/v1/schema", json=schema)
                created.raise_for_status()

    def upsert(self, hypothesis_id: str, version: int, title: str, vector: list[float]) -> bool:
        if self.backend != "weaviate" or self.url is None:
            return False
        object_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"immunomet:{hypothesis_id}:{version}"))
        body = {
            "class": "NetworkHypothesis",
            "id": object_id,
            "properties": {"hypothesisId": hypothesis_id, "title": title, "version": version},
            "vector": vector,
        }
        try:
            with httpx.Client(timeout=2.5) as client:
                response = client.put(f"{self.url}/v1/objects/{object_id}", json=body)
                if response.status_code not in {200, 201, 204}:
                    response = client.post(f"{self.url}/v1/objects", json=body)
                response.raise_for_status()
            return True
        except Exception as exc:  # noqa: BLE001
            log.info("weaviate upsert failed: %s", exc)
            return False


def narrate_with_llm(settings: Settings, template: dict) -> dict:
    if not settings.llm_api_key:
        return template
    base = (settings.llm_base_url or "https://api.openai.com/v1").rstrip("/")
    prompt = (
        "Rewrite the network-validation narrative in English and Persian. "
        "Use only the statuses, symbols, accessions, and citations already in the template. "
        "Do not add differential expression, p-values, or new biology. "
        "Return JSON with keys en and fa.\n\n"
        f"Template EN: {template['en']}\nTemplate FA: {template['fa']}"
    )
    try:
        with httpx.Client(timeout=20) as client:
            response = client.post(
                f"{base}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                json={
                    "model": settings.llm_model,
                    "temperature": 0.2,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You paraphrase a deterministic network screen. You never invent measurements.",
                        },
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
        import json

        start = text.find("{")
        end = text.rfind("}")
        parsed = json.loads(text[start : end + 1])
        if not parsed.get("en") or not parsed.get("fa"):
            return template
        return {"en": parsed["en"], "fa": parsed["fa"], "source": "llm"}
    except Exception as exc:  # noqa: BLE001
        log.info("llm narrative skipped: %s", exc)
        return template
