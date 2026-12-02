"""SI-3 fit. Scope of a registration, not agreement with the prior."""

from __future__ import annotations

import networkx as nx

from app.network.catalog import NODES, TISSUES


def _clip(value: float) -> float:
    return max(0.0, min(25.0, value))


def score_fit(design: dict) -> dict:
    kinds = {node["symbol"]: NODES[node["symbol"]]["kind"] for node in design["nodes"]}
    cytokines = [symbol for symbol, kind in kinds.items() if kind == "cytokine"]
    metabolites = [symbol for symbol, kind in kinds.items() if kind in {"metabolite", "peptide"}]
    edges = design["edges"]

    graph = nx.Graph()
    graph.add_nodes_from(kinds)
    graph.add_edges_from((edge["source"], edge["target"]) for edge in edges)
    components = nx.number_connected_components(graph) if graph.number_of_nodes() else 0
    isolates = [node for node, degree in graph.degree() if degree == 0]

    network = 0.0
    if cytokines:
        network += 6
    if len(cytokines) >= 2:
        network += 4
    if len(edges) >= 2:
        network += 7
    if len(edges) >= 3:
        network += 3
    if kinds and components == 1 and not isolates:
        network += 5
    network = _clip(network)

    tissue = 0.0
    if design.get("tissue") in TISSUES:
        tissue += 10
    if str(design.get("contrast") or "").strip():
        tissue += 8
    if design.get("species") in {"human", "mouse"}:
        tissue += 7
    tissue = _clip(tissue)

    coupling = 0.0
    if metabolites:
        coupling += 8
    coupled = False
    for edge in edges:
        pair = {kinds[edge["source"]], kinds[edge["target"]]}
        if "cytokine" in pair and pair & {"metabolite", "peptide"}:
            coupled = True
    if coupled:
        coupling += 12
    if edges and all(edge["relation"] in {"induces", "inhibits"} for edge in edges):
        coupling += 5
    coupling = _clip(coupling)

    rigor = 0.0
    hypothesis = str(design.get("hypothesis") or "").strip()
    plan = str(design.get("analysis_plan") or "").strip()
    if len(hypothesis) >= 40:
        rigor += 4
    if len(hypothesis) >= 80:
        rigor += 3
    if len(plan) >= 40:
        rigor += 4
    if str(design.get("primary_endpoint") or "").strip():
        rigor += 4
    layers = design.get("declared_layers") or []
    if len(layers) >= 2:
        rigor += 6
    elif len(layers) == 1:
        rigor += 3
    if design.get("tissue") in TISSUES and design.get("species") and str(design.get("contrast") or "").strip():
        rigor += 4
    rigor = _clip(rigor)

    total = round(network + tissue + coupling + rigor, 1)
    parts = [
        {"id": "network", "points": network, "max": 25, "label_en": "Cytokine network", "label_fa": "شبکه سیتوکین"},
        {"id": "tissue", "points": tissue, "max": 25, "label_en": "Metabolic tissue", "label_fa": "بافت متابولیک"},
        {"id": "coupling", "points": coupling, "max": 25, "label_en": "Metabolite coupling", "label_fa": "اتصال متابولیت"},
        {"id": "rigor", "points": rigor, "max": 25, "label_en": "Pre-registration rigor", "label_fa": "دقت پیش‌ثبت"},
    ]
    return {
        "total": total,
        "ready": total >= 70,
        "threshold": 70,
        "parts": parts,
        "note_en": "Fit scores whether the registration is in scope for SI-3. It is not concordance and it is not predictive accuracy.",
        "note_fa": "امتیاز می‌گوید ثبت در دامنه SI-3 هست یا نه. نه هم‌خوانی با پیشین است و نه دقت پیش‌بینی.",
    }
