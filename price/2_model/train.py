"""Bước 2: train model đoán giá thuê, chấm điểm, so với cách tính trung vị, lưu price_model.pkl.

Chạy: uv run python price/2_model/train.py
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
from features import FEATURES, featurize  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HELD_OUT_WARDS = ["Phường Hiệp Bình", "Phường Tân Thuận", "Xã Nhà Bè", "Phường Cầu Kiệu"]  # model chưa từng thấy


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """Bỏ tin giá bất thường: giá/m² lệch quá xa trung vị của cùng vùng + loại. Không dùng cột is_outlier (ngoài đời không có)."""
    ppm = df["price"] / df["area_m2"]
    med = ppm.groupby([df["zone"], df["category"]]).transform("median")
    return df[(ppm > 0.55 * med) & (ppm < 1.7 * med)]


def pick_held_out_wards(df: pd.DataFrame) -> list[str]:
    """4 phường bị giấu hoàn toàn để chấm 'phường chưa từng thấy'. Dữ liệu thật khác tên thì lấy 4 phường cỡ trung bình."""
    present = [w for w in HELD_OUT_WARDS if w in set(df["ward"])]
    if len(present) == len(HELD_OUT_WARDS):
        return present
    counts = df["ward"].value_counts()
    if len(counts) < 8:
        raise ValueError(f"Cần dữ liệu từ ít nhất 8 phường để giấu 4 phường chấm điểm, hiện chỉ có {len(counts)}.")
    mid = len(counts) // 2
    return list(counts.index[mid - 2: mid + 2])


def baseline_predict(train: pd.DataFrame, test: pd.DataFrame, min_samples: int = 5) -> np.ndarray:
    """Cách 'tra bảng': trung vị giá/m² của (phường, loại); phường < 5 tin thì lùi về (vùng, loại)."""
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
    # Đoán log(giá/m²) rồi nhân lại diện tích: cây quyết định không ngoại suy được theo diện tích, còn giá/m² thì ổn định.
    return RandomForestRegressor(n_estimators=200, min_samples_leaf=2, random_state=seed, n_jobs=-1).fit(
        featurize(df), np.log(df["price"] / df["area_m2"]))


def run(df: pd.DataFrame, out_dir: Path, seed: int = 42) -> dict:
    df = clean(df)
    held_wards = pick_held_out_wards(df)
    held = df[df["ward"].isin(held_wards)]
    rest = df[~df["ward"].isin(held_wards)]
    train, test = train_test_split(rest, test_size=0.2, random_state=seed)

    model = fit(train, seed)
    predict = lambda m, d: np.exp(m.predict(featurize(d))) * d["area_m2"].to_numpy()
    results = {
        "n_train": len(train), "n_test": len(test), "n_held_out_rows": len(held),
        "test_ml": score(test["price"], predict(model, test)),
        "test_baseline": score(test["price"], baseline_predict(train, test)),
        # Phường chưa từng có trong dữ liệu học: baseline phải lùi về giá vùng, ML dùng vị trí.
        "unseen_wards_ml": score(held["price"], predict(model, held)),
        "unseen_wards_baseline": score(held["price"], baseline_predict(train, held)),
    }
    # Sai số theo từng nhóm: con số tổng có thể che mất nhóm yếu (loại tin, vùng, phường ít tin).
    ape = (np.abs(predict(model, test) - test["price"]) / test["price"] * 100).to_numpy()
    ward_size = pd.cut(test["ward"].map(train.groupby("ward").size()).fillna(0), [-1, 10, 60, np.inf],
                       labels=["<=10 tin", "11-60 tin", ">60 tin"])

    def by(keys) -> dict:
        grouped = pd.DataFrame({"k": keys.to_numpy(), "ape": ape}).groupby("k", observed=True)["ape"]
        return {str(k): {"n": int(v.size), "MAPE_%": round(float(v.mean()), 1)} for k, v in grouped}

    results.update(test_by_category=by(test["category"]), test_by_zone=by(test["zone"]), test_by_ward_size=by(ward_size))
    final = fit(rest, seed)  # bản dùng thật: học trên toàn bộ dữ liệu (trừ tập chấm điểm đã công bố ở trên)
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final, "features": FEATURES, "target": "log_price_per_m2", "sklearn_version": sklearn.__version__,
                 "trained_at": datetime.now(timezone.utc).isoformat(), "metrics": results}, out_dir / "price_model.pkl")
    (out_dir / "metrics.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), "utf-8")
    return results


def load_listings(path: Path) -> pd.DataFrame:
    """Đọc CSV; xuất từ DB thật không có cột zone nên gắn theo wards.csv (phường lạ coi như 'ring')."""
    data = pd.read_csv(path)
    if "zone" not in data:
        wards = pd.read_csv(ROOT / "price/0_market/wards.csv", dtype={"ward_code": str})
        data["zone"] = data["ward_code"].astype(str).map(dict(zip(wards["ward_code"], wards["zone"]))).fillna("ring")
    return data


if __name__ == "__main__":
    data = load_listings(ROOT / "price/data/listings.csv")
    if data.empty:
        raise SystemExit("Không có tin nào trong price/data/listings.csv. Kiểm tra DB đã có tin đăng chưa và container Postgres có đang chạy không.")
    print(f"Dữ liệu: {len(data)} tin, {data['ward'].nunique()} phường.", "Ít hơn 1.500 tin nên kết quả có thể chưa đáng tin." if len(data) < 1500 else "")
    res = run(data, ROOT / "price/artifacts")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print("\nĐã lưu price/artifacts/price_model.pkl (đừng mở file .pkl lạ, chỉ mở file do mình tạo)")
