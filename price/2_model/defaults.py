"""Descriptive metadata from training rows only. Counts do not imply service coverage."""
import pandas as pd

from features import CATEGORIES

DATA_NOTE = "simulated"


def category_defaults(df: pd.DataFrame) -> dict:
    return {cat: {"area_m2": int(round(float(rows["area_m2"].median()))),
                  "furnishing_status": rows["furnishing_status"].mode().iloc[0]}
            for cat, rows in df.groupby("category")}


def ward_positions(df: pd.DataFrame) -> dict:
    return {str(code): {"name": rows["ward"].iloc[0], "lat": round(float(rows["lat"].mean()), 6),
                        "lon": round(float(rows["lon"].mean()), 6),
                        "samples": {cat: int((rows["category"] == cat).sum()) for cat in CATEGORIES}}
            for code, rows in df.groupby("ward_code")}


def input_ranges(df: pd.DataFrame) -> dict:
    return {cat: {"area_m2": [float(rows["area_m2"].min()), float(rows["area_m2"].max())],
                  "furnishing_status": sorted(rows["furnishing_status"].unique())}
            for cat, rows in df.groupby("category")}
