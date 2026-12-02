from app.network.benchmark import run_benchmark
from app.network.catalog import DATASETS, NODES, PRIOR, SNAPSHOT_ID
from app.network.fit import score_fit
from app.network.validator import content_hash, neighborhood, normalize, validate


def test_neighborhood_names_context_without_turning_it_into_an_edge():
    local = neighborhood("TNF")
    assert any(edge["id"] == "P01" for edge in local["incoming"])
    assert any(note["id"] == "C01" for note in local["context"])


def test_catalog_is_internally_consistent():
    ids = [edge["id"] for edge in PRIOR]
    assert len(ids) == len(set(ids))
    pairs = [(edge["source"], edge["target"]) for edge in PRIOR]
    assert len(pairs) == len(set(pairs))
    for edge in PRIOR:
        assert edge["source"] in NODES
        assert edge["target"] in NODES
        assert edge["sign"] == (1 if edge["relation"] == "induces" else -1)
        assert 0 < edge["weight"] <= 1
    accessions = [item["accession"] for item in DATASETS]
    assert len(accessions) == len(set(accessions))
    known = set(accessions)
    for item in DATASETS:
        if item["mirror_of"]:
            assert item["mirror_of"] in known
    assert len(SNAPSHOT_ID) == 64


def test_canonical_adipose_is_aligned_and_cites_shi():
    report = run_benchmark()
    assert report["passes_acceptance"]
    adipose = next(row for row in report["cases"] if row["id"] == "adipose-palmitate-tnf-ceramide")
    assert adipose["band"] == "aligned"
    assert adipose["concordance"] >= 70


def test_reversed_itaconate_is_divergent_but_can_still_fit_si3():
    body = {
        "title": "Itaconate drives IL-1β",
        "tissue": "adipose",
        "species": "human",
        "contrast": "activated macrophages in obese subcutaneous adipose",
        "hypothesis": "Itaconate is proposed to induce IL-1β in adipose macrophages. This registration is intentionally opposite the Mills prior.",
        "analysis_plan": "Lock the arrow before looking at a new cohort, then compare the edge table with immunomet-prior 1.0.0.",
        "primary_endpoint": "Direction of the itaconate to IL-1β arrow against the locked prior.",
        "declared_layers": ["transcriptome", "metabolome"],
        "nodes": [
            {"symbol": "ITACONATE", "x": 0, "y": 0},
            {"symbol": "IL1B", "x": 10, "y": 0},
        ],
        "edges": [{"source": "ITACONATE", "target": "IL1B", "relation": "induces"}],
    }
    result = validate(body)
    assert result["edges"][0]["status"] == "contradicted"
    assert result["band"] == "divergent"
    assert "29590092" in result["edges"][0]["sentence_en"]
    fit = score_fit(normalize(body))
    assert fit["ready"]
    assert fit["total"] >= 70
    assert "logFC" not in result["narrative_en"]
    assert "significantly" not in result["narrative_en"].lower()


def test_leucine_to_tnf_stays_unsupported_and_keeps_context():
    body = {
        "title": "Leucine induces TNF",
        "tissue": "adipose",
        "species": "human",
        "contrast": "obese versus lean",
        "hypothesis": "Leucine induces TNF.",
        "analysis_plan": "",
        "primary_endpoint": "edge",
        "declared_layers": ["metabolome", "transcriptome"],
        "nodes": [{"symbol": "LEUCINE"}, {"symbol": "TNF"}],
        "edges": [{"source": "LEUCINE", "target": "TNF", "relation": "induces"}],
    }
    result = validate(body)
    edge = result["edges"][0]
    assert edge["status"] == "unsupported"
    assert edge["credit"] == 0
    assert any(note["id"] == "C02" for note in edge["context"])
    assert "Newgard" in edge["sentence_en"]


def test_same_body_reproduces_the_same_hash():
    body = {
        "title": "Succinate",
        "tissue": "adipose",
        "species": "mouse",
        "contrast": "LPS-activated macrophages",
        "hypothesis": "Succinate induces IL-1β.",
        "analysis_plan": "",
        "primary_endpoint": "IL-1β",
        "declared_layers": ["transcriptome"],
        "nodes": [{"symbol": "SUCCINATE", "x": 3, "y": 9}, {"symbol": "IL1B", "x": 1, "y": 1}],
        "edges": [{"source": "SUCCINATE", "target": "IL1B", "relation": "induces"}],
    }
    first = validate(body)
    second = validate(body)
    assert first["result_hash"] == second["result_hash"]
    assert first["concordance"] == second["concordance"]
    moved = {
        **body,
        "nodes": [{"symbol": "IL1B", "x": 80, "y": 80}, {"symbol": "SUCCINATE", "x": 0, "y": 0}],
    }
    assert content_hash(normalize(body)) == content_hash(normalize(moved))
    assert validate(moved)["result_hash"] == first["result_hash"]


def test_human_only_glucose_edge_does_not_transfer_silently_to_mouse():
    body = {
        "title": "Mouse glucose",
        "tissue": "pancreas",
        "species": "mouse",
        "contrast": "islets",
        "hypothesis": "Glucose induces IL-1β in mouse islets.",
        "analysis_plan": "",
        "primary_endpoint": "IL-1β",
        "declared_layers": ["transcriptome"],
        "nodes": [{"symbol": "GLUCOSE"}, {"symbol": "IL1B"}],
        "edges": [{"source": "GLUCOSE", "target": "IL1B", "relation": "induces"}],
    }
    result = validate(body)
    assert result["edges"][0]["status"] == "species_mismatch"
    assert "12235117" in result["edges"][0]["sentence_en"]


def test_hiding_the_itaconate_edge_removes_support():
    body = {
        "title": "Itaconate brake",
        "tissue": "adipose",
        "species": "human",
        "contrast": "adipose",
        "hypothesis": "Itaconate restrains IL-1β.",
        "analysis_plan": "",
        "primary_endpoint": "direction",
        "declared_layers": ["transcriptome"],
        "nodes": [{"symbol": "ITACONATE"}, {"symbol": "IL1B"}],
        "edges": [{"source": "ITACONATE", "target": "IL1B", "relation": "inhibits"}],
    }
    full = validate(body)
    hidden = validate(body, hide_edge_ids=["P06"])
    assert full["band"] == "aligned"
    assert hidden["band"] == "divergent"
    assert hidden["edges"][0]["status"] == "unsupported"
    assert full["result_hash"] == validate(body)["result_hash"]
