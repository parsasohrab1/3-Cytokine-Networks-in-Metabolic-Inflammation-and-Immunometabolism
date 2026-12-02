"""Compare a directed cytokine–metabolite hypothesis with the versioned prior."""

from __future__ import annotations

import hashlib
import json

import networkx as nx

from app.network.catalog import (
    CONTEXT,
    DATASETS,
    ENGINE,
    ENGINE_VERSION,
    LAYERS,
    NODE_ORDER,
    NODES,
    PARAMS,
    PARAMETER_HASH,
    PRIOR,
    RELATIONS,
    SNAPSHOT_ID,
    SPECIES,
    TISSUES,
    context_for,
)

PRIOR_BY_PAIR = {(edge["source"], edge["target"]): edge for edge in PRIOR}
PRIOR_GRAPH = nx.DiGraph()
for _edge in PRIOR:
    PRIOR_GRAPH.add_edge(_edge["source"], _edge["target"], **_edge)

STATUS_EN = {
    "supported": "supported by the prior",
    "contradicted": "contradicted by the prior",
    "indirect": "only an indirect path in the prior",
    "direction_mismatch": "the prior arrow points the other way",
    "tissue_mismatch": "the prior supports the arrow in another tissue",
    "species_mismatch": "the prior experiment used another species",
    "unsupported": "absent from the prior",
}
STATUS_FA = {
    "supported": "هم‌سو با پیشین",
    "contradicted": "ناسازگار با پیشین",
    "indirect": "فقط یک مسیر غیرمستقیم در پیشین",
    "direction_mismatch": "پیکان پیشین سمت دیگر را نشان می‌دهد",
    "tissue_mismatch": "پیشین همین پیکان را در بافت دیگری حمایت می‌کند",
    "species_mismatch": "آزمایش پیشین گونه دیگری بوده است",
    "unsupported": "در پیشین نیست",
}


class HypothesisError(ValueError):
    pass


def _arrow(source: str, target: str, relation: str) -> str:
    return f"{source} → {target} ({relation})"


def normalize(body: dict) -> dict:
    tissue = body.get("tissue")
    species = body.get("species")
    if tissue not in TISSUES:
        raise HypothesisError("tissue must be adipose, liver, or pancreas")
    if species not in SPECIES:
        raise HypothesisError("species must be human or mouse")
    raw_nodes = body.get("nodes") or []
    raw_edges = body.get("edges") or []
    if not isinstance(raw_nodes, list) or not isinstance(raw_edges, list):
        raise HypothesisError("nodes and edges must be lists")
    if len(raw_nodes) > 12:
        raise HypothesisError("a hypothesis can carry at most 12 nodes")
    if len(raw_edges) > 16:
        raise HypothesisError("a hypothesis can carry at most 16 edges")
    if len(raw_edges) < 1:
        raise HypothesisError("at least one edge is required")

    nodes = []
    seen = set()
    for node in raw_nodes:
        symbol = str(node.get("symbol") or "").upper()
        if symbol not in NODES:
            raise HypothesisError(f"unknown symbol: {symbol}")
        if symbol in seen:
            raise HypothesisError(f"duplicate symbol: {symbol}")
        seen.add(symbol)
        nodes.append(
            {
                "symbol": symbol,
                "kind": NODES[symbol]["kind"],
                "x": float(node.get("x") or 0),
                "y": float(node.get("y") or 0),
            }
        )

    edges = []
    seen_edges = set()
    for edge in raw_edges:
        source = str(edge.get("source") or "").upper()
        target = str(edge.get("target") or "").upper()
        relation = edge.get("relation")
        if relation not in RELATIONS:
            raise HypothesisError("relation must be induces or inhibits")
        if source not in seen or target not in seen:
            raise HypothesisError("every edge endpoint must be a node on the hypothesis")
        if source == target:
            raise HypothesisError("self-loops are not part of a network hypothesis")
        key = (source, target, relation)
        if key in seen_edges:
            raise HypothesisError(f"duplicate edge: {source} {relation} {target}")
        seen_edges.add(key)
        edges.append(
            {
                "source": source,
                "target": target,
                "relation": relation,
                "sign": RELATIONS[relation],
            }
        )

    declared = list(body.get("declared_layers") or [])
    for layer in declared:
        if layer not in LAYERS:
            raise HypothesisError("declared layers must be transcriptome, proteome, or metabolome")

    nodes.sort(key=lambda item: item["symbol"])
    edges.sort(key=lambda item: (item["source"], item["target"], item["relation"]))
    return {
        "title": str(body.get("title") or "").strip(),
        "tissue": tissue,
        "species": species,
        "contrast": str(body.get("contrast") or "").strip(),
        "hypothesis": str(body.get("hypothesis") or "").strip(),
        "analysis_plan": str(body.get("analysis_plan") or "").strip(),
        "primary_endpoint": str(body.get("primary_endpoint") or "").strip(),
        "declared_layers": declared,
        "nodes": nodes,
        "edges": edges,
    }


def scientific_body(payload: dict) -> dict:
    """Layout is not science. The lock hash uses this object."""
    return {
        "title": payload["title"],
        "tissue": payload["tissue"],
        "species": payload["species"],
        "contrast": payload["contrast"],
        "hypothesis": payload["hypothesis"],
        "analysis_plan": payload["analysis_plan"],
        "primary_endpoint": payload["primary_endpoint"],
        "declared_layers": list(payload["declared_layers"]),
        "nodes": [{"symbol": node["symbol"], "kind": node["kind"]} for node in payload["nodes"]],
        "edges": [
            {
                "source": edge["source"],
                "target": edge["target"],
                "relation": edge["relation"],
                "sign": edge["sign"],
            }
            for edge in payload["edges"]
        ],
    }


def content_hash(payload: dict) -> str:
    body = json.dumps(scientific_body(payload), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _dataset_hits(source: str, target: str, tissue: str, species: str, declared: list[str]) -> list[dict]:
    wanted = set(declared or LAYERS)
    symbols = {source, target}
    hits = []
    for item in DATASETS:
        if item["mirror_of"] or item["layer"] not in wanted:
            continue
        if tissue not in item["tissues"] or item["species"] != species:
            continue
        if item["layer"] == "metabolome":
            matched = sorted(symbols & set(item["metabolites"]))
        else:
            matched = sorted(symbols & set(item["symbols"]))
        if not matched:
            continue
        hits.append(
            {
                "accession": item["accession"],
                "repository": item["repository"],
                "layer": item["layer"],
                "matched": matched,
                "citation": item["citation"],
                "url": item["url"],
                "caveat_en": item["caveat_en"],
                "caveat_fa": item["caveat_fa"],
            }
        )
    return hits


def _coverage_clause(hits: list[dict], lang: str) -> str:
    if not hits:
        return "هیچ مجموعه داده بافتی به این یال نچسبید." if lang == "fa" else "No tissue dataset in the snapshot attaches to this edge."
    parts = []
    for hit in hits:
        matched = ", ".join(hit["matched"])
        if lang == "fa":
            parts.append(f"{hit['repository']} {hit['accession']} ({hit['layer']}) روی {matched}")
        else:
            parts.append(f"{hit['repository']} {hit['accession']} ({hit['layer']}) on {matched}")
    if lang == "fa":
        return "پوشش داده، نه فراخوان افتراقی: " + "؛ ".join(parts) + "."
    return "Data coverage, not a differential call: " + "; ".join(parts) + "."


def _indirect(source: str, target: str, sign: int, tissue: str, species: str, graph: nx.DiGraph) -> dict | None:
    if source not in graph or target not in graph:
        return None
    best = None
    try:
        paths = nx.all_simple_paths(graph, source, target, cutoff=2)
    except nx.NetworkXError:
        return None
    for path in paths:
        if len(path) != 3:
            continue
        first = graph.edges[path[0], path[1]]
        second = graph.edges[path[1], path[2]]
        if tissue not in first["tissues"] or tissue not in second["tissues"]:
            continue
        if species not in first["species"] or species not in second["species"]:
            continue
        if first["sign"] * second["sign"] != sign:
            continue
        credit = round(PARAMS["indirect_factor"] * min(first["weight"], second["weight"]), 4)
        if best is None or credit > best["credit"]:
            best = {"via": path[1], "credit": credit, "ids": [first["id"], second["id"]]}
    return best


def _prior_view(hide_edge_ids: list[str] | None) -> tuple[dict, nx.DiGraph]:
    hidden = set(hide_edge_ids or [])
    if not hidden:
        return PRIOR_BY_PAIR, PRIOR_GRAPH
    edges = [edge for edge in PRIOR if edge["id"] not in hidden]
    by_pair = {(edge["source"], edge["target"]): edge for edge in edges}
    graph = nx.DiGraph()
    for edge in edges:
        graph.add_edge(edge["source"], edge["target"], **edge)
    return by_pair, graph


def _judge(
    edge: dict,
    tissue: str,
    species: str,
    by_pair: dict | None = None,
    graph: nx.DiGraph | None = None,
) -> tuple[str, float, dict | None, dict | None]:
    by_pair = PRIOR_BY_PAIR if by_pair is None else by_pair
    graph = PRIOR_GRAPH if graph is None else graph
    direct = by_pair.get((edge["source"], edge["target"]))
    if direct is not None:
        sign_ok = direct["sign"] == edge["sign"]
        tissue_ok = tissue in direct["tissues"]
        species_ok = species in direct["species"]
        if not sign_ok:
            return "contradicted", 0.0, direct, None
        if not tissue_ok:
            return "tissue_mismatch", round(direct["weight"] * PARAMS["tissue_factor"], 4), direct, None
        if not species_ok:
            return "species_mismatch", round(direct["weight"] * PARAMS["species_factor"], 4), direct, None
        return "supported", direct["weight"], direct, None
    reverse = by_pair.get((edge["target"], edge["source"]))
    if reverse is not None and tissue in reverse["tissues"]:
        return "direction_mismatch", PARAMS["direction_credit"], reverse, None
    via = _indirect(edge["source"], edge["target"], edge["sign"], tissue, species, graph)
    if via is not None:
        return "indirect", via["credit"], None, via
    return "unsupported", 0.0, None, None


def _sentences(edge: dict, status: str, direct: dict | None, via: dict | None, hits: list[dict], notes: list[dict]) -> tuple[str, str]:
    arrow = _arrow(edge["source"], edge["target"], edge["relation"])
    cover_en = _coverage_clause(hits, "en")
    cover_fa = _coverage_clause(hits, "fa")
    if status == "indirect" and via is not None:
        en = (
            f"{arrow} is {STATUS_EN[status]}, through {via['via']} ({', '.join(via['ids'])}). {cover_en}"
        )
        fa = f"{arrow} {STATUS_FA[status]} است، از راه {via['via']} ({', '.join(via['ids'])}). {cover_fa}"
        return en, fa
    if status == "unsupported":
        extra_en = ""
        extra_fa = ""
        if notes:
            extra_en = " Context, not support: " + " ".join(f"{note['text_en']} {note['citation']}" for note in notes)
            extra_fa = " زمینه، نه حمایت: " + " ".join(f"{note['text_fa']} {note['citation']}" for note in notes)
        return f"{arrow} is {STATUS_EN[status]}.{extra_en}", f"{arrow} {STATUS_FA[status]}.{extra_fa}"
    claim_en = direct["claim_en"] if direct else ""
    claim_fa = direct["claim_fa"] if direct else ""
    citation = direct["citation"] if direct else ""
    ident = direct["id"] if direct else ""
    if status == "direction_mismatch" and direct is not None:
        en = (
            f"{arrow} is {STATUS_EN[status]}. The prior edge {direct['id']} runs "
            f"{direct['source']} → {direct['target']} ({direct['relation']}). {direct['claim_en']} {citation}"
        )
        fa = (
            f"{arrow} {STATUS_FA[status]}. یال پیشین {direct['id']} از "
            f"{direct['source']} به {direct['target']} ({direct['relation']}) است. {direct['claim_fa']} {citation}"
        )
        return en, fa
    en = f"{arrow} is {STATUS_EN[status]} ({ident}, weight {direct['weight'] if direct else 0}). {claim_en} {citation} {cover_en}"
    fa = f"{arrow} {STATUS_FA[status]} است ({ident}، وزن {direct['weight'] if direct else 0}). {claim_fa} {citation} {cover_fa}"
    return en, fa


def _band(score: float) -> str:
    if score >= PARAMS["aligned_min"]:
        return "aligned"
    if score >= PARAMS["partial_min"]:
        return "partial"
    return "divergent"


def validate(body: dict, hide_edge_ids: list[str] | None = None) -> dict:
    payload = normalize(body)
    tissue = payload["tissue"]
    species = payload["species"]
    declared = payload["declared_layers"] or list(LAYERS)
    used_symbols = {edge["source"] for edge in payload["edges"]} | {edge["target"] for edge in payload["edges"]}
    notes = context_for(used_symbols, tissue)
    by_pair, graph = _prior_view(hide_edge_ids)

    judged = []
    for edge in payload["edges"]:
        status, credit, direct, via = _judge(edge, tissue, species, by_pair, graph)
        hits = []
        if status in {"supported", "indirect"}:
            hits = _dataset_hits(edge["source"], edge["target"], tissue, species, declared)
        edge_notes = []
        if status == "unsupported":
            edge_notes = context_for({edge["source"], edge["target"]}, tissue)
        sentence_en, sentence_fa = _sentences(edge, status, direct, via, hits, edge_notes)
        judged.append(
            {
                "source": edge["source"],
                "target": edge["target"],
                "relation": edge["relation"],
                "sign": edge["sign"],
                "status": status,
                "credit": credit,
                "prior_id": direct["id"] if direct else None,
                "via": via["via"] if via else None,
                "datasets": hits,
                "context": [
                    {"id": note["id"], "citation": note["citation"], "text_en": note["text_en"], "text_fa": note["text_fa"]}
                    for note in edge_notes
                ],
                "sentence_en": sentence_en,
                "sentence_fa": sentence_fa,
            }
        )

    credits = [item["credit"] for item in judged]
    mean_credit = sum(credits) / len(credits)
    score = mean_credit * 100.0
    contradictions = sum(1 for item in judged if item["status"] == "contradicted")
    mismatches = sum(1 for item in judged if item["status"] == "direction_mismatch")
    score -= contradictions * PARAMS["contradiction_penalty"]
    score -= mismatches * PARAMS["direction_penalty"]

    layers = set()
    supported = [item for item in judged if item["status"] == "supported"]
    if supported and contradictions == 0:
        for item in supported:
            for hit in item["datasets"]:
                layers.add(hit["layer"])
        if "transcriptome" in layers and "metabolome" in layers:
            score += PARAMS["omics_bonus_full"]
        elif len(layers) >= 2:
            score += PARAMS["omics_bonus_partial"]

    score = round(max(0.0, min(100.0, score)), 1)
    graph = nx.Graph()
    graph.add_nodes_from(node["symbol"] for node in payload["nodes"])
    graph.add_edges_from((edge["source"], edge["target"]) for edge in payload["edges"])
    components = nx.number_connected_components(graph) if graph.number_of_nodes() else 0
    cytokines = [node["symbol"] for node in payload["nodes"] if node["kind"] == "cytokine"]
    metabolites = [node["symbol"] for node in payload["nodes"] if node["kind"] in {"metabolite", "peptide"}]

    result = {
        "engine": ENGINE,
        "engine_version": ENGINE_VERSION,
        "prior_snapshot": SNAPSHOT_ID,
        "parameter_hash": PARAMETER_HASH,
        "explanation_source": "deterministic_prior",
        "concordance": score,
        "band": _band(score),
        "edges": judged,
        "layers": sorted(layers),
        "graph": {
            "components": components,
            "cytokines": cytokines,
            "metabolites": metabolites,
            "node_count": graph.number_of_nodes(),
            "edge_count": graph.number_of_edges(),
        },
        "context": [
            {"id": note["id"], "citation": note["citation"], "text_en": note["text_en"], "text_fa": note["text_fa"]}
            for note in notes
        ],
        "formula_en": (
            "Concordance is the mean prior credit of the edges, minus a fixed penalty for each contradiction "
            "or reversed arrow, plus a small multi-omics coverage bonus when a supported edge set touches "
            "more than one measured layer. It is recovery of immunomet-prior, not a prospective accuracy."
        ),
        "formula_fa": (
            "هم‌خوانی میانگین اعتبار پیشین یال‌هاست، منهای جریمه ثابت هر تناقض یا پیکان وارونه، "
            "به‌علاوه یک پاداش کوچک پوشش چنداومیکی وقتی مجموعه یال‌های هم‌سو بیش از یک لایه اندازه‌گیری‌شده را لمس کند. "
            "این بازیابی immunomet-prior است، نه دقت آینده‌نگر."
        ),
    }
    result["result_hash"] = _result_hash(result)
    result["narrative_en"] = " ".join(item["sentence_en"] for item in judged) + " " + result["formula_en"]
    result["narrative_fa"] = " ".join(item["sentence_fa"] for item in judged) + " " + result["formula_fa"]
    result["narrative_source"] = "template"
    if hide_edge_ids:
        result["hidden_edges"] = sorted(set(hide_edge_ids))
    return result


def _result_hash(result: dict) -> str:
    body = {
        "concordance": result["concordance"],
        "band": result["band"],
        "edges": [
            {"source": item["source"], "target": item["target"], "status": item["status"], "credit": item["credit"]}
            for item in result["edges"]
        ],
        "snapshot": result["prior_snapshot"],
        "parameters": result["parameter_hash"],
    }
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def neighborhood(symbol: str) -> dict:
    symbol = symbol.upper()
    if symbol not in NODES:
        raise HypothesisError(f"unknown symbol: {symbol}")
    outgoing = []
    incoming = []
    for edge in PRIOR:
        view = {
            "id": edge["id"],
            "source": edge["source"],
            "target": edge["target"],
            "relation": edge["relation"],
            "sign": edge["sign"],
            "weight": edge["weight"],
            "tissues": edge["tissues"],
            "species": edge["species"],
            "claim_en": edge["claim_en"],
            "claim_fa": edge["claim_fa"],
            "citation": edge["citation"],
        }
        if edge["source"] == symbol:
            outgoing.append(view)
        elif edge["target"] == symbol:
            incoming.append(view)
    related = [note for note in CONTEXT if symbol in note["symbols"]]
    return {
        "symbol": symbol,
        "kind": NODES[symbol]["kind"],
        "name_en": NODES[symbol]["name_en"],
        "name_fa": NODES[symbol]["name_fa"],
        "outgoing": outgoing,
        "incoming": incoming,
        "context": related,
        "backend": "memory",
    }


def embed(payload: dict, validation: dict) -> list[float]:
    present = {node["symbol"] for node in payload["nodes"]}
    vector: list[float] = []
    for tissue in TISSUES:
        vector.append(1.0 if payload["tissue"] == tissue else 0.0)
    for species in SPECIES:
        vector.append(1.0 if payload["species"] == species else 0.0)
    signed = {symbol: 0.0 for symbol in NODE_ORDER}
    for edge in payload["edges"]:
        signed[edge["source"]] += edge["sign"]
        signed[edge["target"]] += edge["sign"] * 0.5
    for symbol in NODE_ORDER:
        vector.append(1.0 if symbol in present else 0.0)
        vector.append(round(signed[symbol] / 3.0, 4))
    vector.append(round(float(validation["concordance"]) / 100.0, 4))
    return vector
