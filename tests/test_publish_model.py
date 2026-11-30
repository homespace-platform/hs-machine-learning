import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("pub", Path(__file__).parents[1] / "price/2_model/publish_model.py")
pub = importlib.util.module_from_spec(spec); spec.loader.exec_module(pub)


def metrics(ml_mape, base_mape, r2):
    return {"test_ml": {"MAPE_%": ml_mape, "R2": r2}, "test_baseline": {"MAPE_%": base_mape, "R2": 0.9}}


def test_gate_accepts_good_model_and_rejects_bad_ones():
    assert pub.problems(metrics(9.7, 10.5, 0.97)) == []
    assert len(pub.problems(metrics(12.0, 10.5, 0.97))) == 1   # worse than the lookup baseline
    assert len(pub.problems(metrics(9.0, 10.5, 0.7))) == 1     # low R2
    assert len(pub.problems(metrics(12.0, 10.5, 0.7))) == 2


def test_weak_groups_only_flags_big_enough_and_much_worse_groups():
    m = metrics(10.0, 11.0, 0.97)
    m["test_by_category"] = {"ROOM": {"n": 200, "MAPE_%": 18.0}, "HOUSE": {"n": 10, "MAPE_%": 40.0}, "APARTMENT": {"n": 150, "MAPE_%": 9.0}}
    m["test_by_zone"] = {"central": {"n": 100, "MAPE_%": 12.0}}
    flagged = pub.weak_groups(m)
    assert len(flagged) == 1 and flagged[0].startswith("ROOM")
    assert pub.weak_groups(metrics(10.0, 11.0, 0.97)) == []  # an old model has no per-group numbers
