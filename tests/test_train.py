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
    df = gen.generate(total=1500, seed=3)
    res = train.run(df, tmp_path)
    bundle = joblib.load(tmp_path / "price_model.pkl")
    assert bundle["features"] == train.FEATURES
    tr, te, held = train.split_data(df)
    assert len(train.FEATURES) == 7
    assert bundle["wards"] == train.ward_positions(tr)
    assert sum(row["n"] for row in res["unseen_by_ward"].values()) == len(held)
    assert len(tr) + len(te) + len(held) + res["n_filtered"] == len(df)
    assert set(tr.ward).isdisjoint(held.ward)
    assert set(tr.index).isdisjoint(te.index)
    pred = np.exp(bundle["model"].predict(train.featurize(te))) * te.area_m2
    assert train.score(te.price, pred) == res["test_ml"]
    assert bundle["ranges"] == train.input_ranges(tr)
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


def test_evaluation_prices_cannot_change_training_filter():
    df = gen.generate(total=600, seed=5)
    tr, te, held = train.split_data(df)
    df.loc[te.index.union(held.index), "price"] *= 100
    tr2, te2, held2 = train.split_data(df)
    assert tr.equals(tr2)
    assert te.index.equals(te2.index) and held.index.equals(held2.index)


def test_only_four_criteria_needed():
    row = gen.generate(total=10).iloc[[0]].copy()
    row["category"] = "APARTMENT"
    row["furnishing_status"] = "BASIC"
    x = train.featurize(row[["category", "area_m2", "lat", "lon", "furnishing_status"]])
    assert x.iloc[0].tolist() == [row.area_m2.iloc[0], row.lat.iloc[0], row.lon.iloc[0], 1, 0, 1, 0]
    assert train.featurize(row.assign(bedroom_count=9, bathroom_count=8, price=1)).equals(x)


@pytest.mark.parametrize("column,value", [("area_m2", 0), ("lat", np.nan), ("lon", np.inf), ("price", -1)])
def test_invalid_data_rejected_before_split(column, value):
    df = gen.generate(total=600, seed=2)
    df.loc[0, column] = value
    with pytest.raises(ValueError):
        train.split_data(df)
