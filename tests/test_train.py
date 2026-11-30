import importlib.util
import sys
from pathlib import Path

import joblib
import pytest
import numpy as np

base = Path(__file__).parents[1] / "price"
sys.path.insert(0, str(base / "2_model"))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


gen = load("gen", base / "1_prepare_data/generate.py")
train = load("train", base / "2_model/train.py")


def test_train_saves_loadable_model_and_beats_zero(tmp_path):
    res = train.run(gen.generate(total=1500, seed=3), tmp_path)
    bundle = joblib.load(tmp_path / "price_model.pkl")
    assert bundle["features"] == train.FEATURES
    assert res["test_ml"]["MAPE_%"] < 25 and res["test_ml"]["R2"] > 0.8
    # the 'unseen wards' set must be scored separately and must not leak into training
    assert res["n_held_out_rows"] > 0
    assert set(res["test_by_category"]) == {"ROOM", "APARTMENT", "HOUSE"} and res["test_by_zone"] and res["test_by_ward_size"]


def test_clean_drops_extreme_price_per_m2():
    df = gen.generate(total=600, seed=5)
    cleaned = train.clean(df)
    assert len(cleaned) < len(df) and cleaned["is_outlier"].mean() < df["is_outlier"].mean()


def test_held_out_wards_fall_back_when_default_names_are_missing():
    df = gen.generate(total=600, seed=2)
    df["ward"] = df["ward"].map(lambda w: "X " + w)  # 'real' wards with different names
    chosen = train.pick_held_out_wards(df)
    assert len(chosen) == 4 and all(w in set(df["ward"]) for w in chosen)
    with pytest.raises(ValueError):
        train.pick_held_out_wards(df[df["ward"].isin(list(df["ward"].unique()[:5]))])
