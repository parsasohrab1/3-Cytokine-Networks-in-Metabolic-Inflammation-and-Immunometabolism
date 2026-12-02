from app.network.trl5 import evaluate


def test_trl5_gates_pass_on_the_committed_snapshot():
    report = evaluate()
    assert report["passed"], report["checks"]
    assert report["splits"]["landmark"]["accuracy"] >= 0.8
    assert report["splits"]["novel"]["accuracy"] >= 0.75
    assert any(row["band_changed"] for row in report["leave_one_out"])
