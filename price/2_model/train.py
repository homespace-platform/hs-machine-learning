"""Step 2: train the rental price model, score it, compare it with a median lookup, save price_model.pkl.

Run: uv run python price/2_model/train.py
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

sys.path.insert(0, str(Path(__file__).parent))
from defaults import DATA_NOTE, category_defaults, input_ranges, ward_positions  # noqa: E402
from features import FEATURES, featurize  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HELD_OUT_WARDS = ["Phường Hiệp Bình", "Phường Tân Thuận", "Xã Nhà Bè", "Phường Cầu Kiệu"]  # never seen while training


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Drop abnormal listings: price/m2 too far from the median of the same zone and category.

    Deliberately ignores the is_outlier column: real data does not have it.
    """
    ppm = df["price"] / df["area_m2"]
    med = ppm.groupby([df["zone"], df["category"]]).transform("median")
    return df[(ppm > 0.55 * med) & (ppm < 1.7 * med)]


def pick_held_out_wards(df: pd.DataFrame) -> list[str]:
    """Four wards hidden completely, to score 'wards the model has never seen'.

    If the data has different ward names, take four wards of median size instead.
    """
    present = [w for w in HELD_OUT_WARDS if w in set(df["ward"])]
    if len(present) == len(HELD_OUT_WARDS):
        return present
    counts = df["ward"].value_counts()
    if len(counts) < 8:
        raise ValueError(f"Need data from at least 8 wards to hold out 4 for scoring; only {len(counts)} found.")
    mid = len(counts) // 2
    return list(counts.index[mid - 2: mid + 2])


def baseline_predict(train: pd.DataFrame, test: pd.DataFrame, min_samples: int = 5) -> np.ndarray:
    """The 'lookup table' way: median price/m2 of (ward, category); a ward with < 5 listings falls back to (zone, category)."""
    t = train.assign(ppm=train["price"] / train["area_m2"])
    by_ward = t.groupby(["ward", "category"])["ppm"].agg(["median", "size"])
    by_zone = t.groupby(["zone", "category"])["ppm"].median()
    out = []
    for r in test.itertuples():
        key = (r.ward, r.category)
        ppm = by_ward.loc[key, "median"] if key in by_ward.index and by_ward.loc[key, "size"] >= min_samples else by_zone[(r.zone, r.category)]
        out.append(ppm * r.area_m2)
    return np.array(out)


def score(y, pred) -> dict:
    return {"MAE": round(float(mean_absolute_error(y, pred))), "MAPE_%": round(float(np.mean(np.abs(y - pred) / y) * 100), 1),
            "R2": round(float(r2_score(y, pred)), 3)}


def fit(df: pd.DataFrame, seed: int = 42) -> RandomForestRegressor:
    # Predict log(price/m2) and multiply by the area afterwards: trees cannot extrapolate along area, price/m2 is stable.
    return RandomForestRegressor(n_estimators=200, min_samples_leaf=2, random_state=seed, n_jobs=-1).fit(
        featurize(df), np.log(df["price"] / df["area_m2"]))


def split_data(df: pd.DataFrame, seed: int = 42):
    """Set both evaluation groups aside before computing any price thresholds."""
    if not np.isfinite(df["price"]).all() or (df["price"] <= 0).any():
        raise ValueError("Expected positive, finite monthly prices")
    featurize(df)  # validate raw inputs before any rows can be filtered out
    held = df["ward"].isin(pick_held_out_wards(df))
    raw_train, test = train_test_split(df[~held], test_size=0.2, random_state=seed)
    return clean(raw_train), test, df[held]


def run(df: pd.DataFrame, out_dir: Path, seed: int = 42) -> dict:
    train, test, held = split_data(df, seed)
    model = fit(train, seed)
    predictions = np.exp(model.predict(featurize(test))) * test["area_m2"].to_numpy()
    held_predictions = np.exp(model.predict(featurize(held))) * held["area_m2"].to_numpy()
    results = {
        "n_train": len(train), "n_test": len(test), "n_held_out_rows": len(held),
        "test_ml": score(test["price"], predictions),
        "test_baseline": score(test["price"], baseline_predict(train, test)),
        # Wards absent from the training data: the baseline must fall back to the zone price, ML uses the location.
        "unseen_wards_ml": score(held["price"], held_predictions),
        "unseen_wards_baseline": score(held["price"], baseline_predict(train, held)),
    }
    # Error per group: the overall number can hide a weak group (category, zone, wards with few listings).
    ape = (np.abs(predictions - test["price"]) / test["price"] * 100).to_numpy()
    ward_size = pd.cut(test["ward"].map(train.groupby("ward").size()).fillna(0), [-1, 10, 60, np.inf],
                       labels=["<=10 listings", "11-60 listings", ">60 listings"])

    def by(keys, errors=ape) -> dict:
        grouped = pd.DataFrame({"k": keys.to_numpy(), "ape": errors}).groupby("k", observed=True)["ape"]
        return {str(k): {"n": int(v.size), "MAPE_%": round(float(v.mean()), 1)} for k, v in grouped}

    results.update(test_by_category=by(test["category"]), test_by_zone=by(test["zone"]), test_by_ward_size=by(ward_size))
    held_ape = np.abs(held_predictions / held["price"].to_numpy() - 1) * 100
    results["unseen_by_ward"] = by(held["ward"], held_ape)
    results["n_filtered"] = len(df) - len(train) - len(test) - len(held)
    results["seed"] = seed
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": FEATURES, "target": "log_price_per_m2", "sklearn_version": sklearn.__version__,
                 "trained_at": datetime.now(timezone.utc).isoformat(), "metrics": results,
                 "defaults": category_defaults(train), "wards": ward_positions(train), "ranges": input_ranges(train), "data_note": DATA_NOTE}, out_dir / "price_model.pkl")
    (out_dir / "metrics.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), "utf-8")
    return results


def load_listings(path: Path) -> pd.DataFrame:
    """Read the CSV. An export from the real DB has no zone column, so derive it from wards.csv (unknown wards count as 'ring')."""
    data = pd.read_csv(path)
    if "zone" not in data:
        wards = pd.read_csv(ROOT / "price/0_market/wards.csv", dtype={"ward_code": str})
        data["zone"] = data["ward_code"].astype(str).map(dict(zip(wards["ward_code"], wards["zone"]))).fillna("ring")
    return data


if __name__ == "__main__":
    data = load_listings(ROOT / "price/data/listings.csv")
    if data.empty:
        raise SystemExit("No listings in price/data/listings.csv. Check that the DB has published listings and the Postgres container is running.")
    print(f"Data: {len(data)} listings, {data['ward'].nunique()} wards.", "Fewer than 1,500 listings, results may be unreliable." if len(data) < 1500 else "")
    res = run(data, ROOT / "price/artifacts")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print("\nSaved price/artifacts/price_model.pkl (never open a .pkl you did not create yourself)")
