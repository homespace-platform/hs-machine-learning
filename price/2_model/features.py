"""Category, location, area and furnishing -> seven numeric columns."""
import numpy as np
import pandas as pd

FURNISH_ORDER = {"UNFURNISHED": 0, "BASIC": 1, "PARTIALLY_FURNISHED": 2, "FULLY_FURNISHED": 3, "LUXURY": 4}
CATEGORIES = ["ROOM", "APARTMENT", "HOUSE"]
NUMERIC = ["area_m2", "lat", "lon"]
FEATURES = NUMERIC + ["furnishing_level"] + [f"cat_{c}" for c in CATEGORIES]


def featurize(df: pd.DataFrame) -> pd.DataFrame:
    x = df[NUMERIC].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(x.to_numpy(dtype=float)).all() or (x["area_m2"] <= 0).any():
        raise ValueError("Expected finite coordinates and positive area")
    x["furnishing_level"] = df["furnishing_status"].map(FURNISH_ORDER)
    if x["furnishing_level"].isna().any() or not df["category"].isin(CATEGORIES).all():
        raise ValueError("Unknown furnishing status or category")
    for c in CATEGORIES:
        x[f"cat_{c}"] = (df["category"] == c).astype(int)
    return x[FEATURES]
