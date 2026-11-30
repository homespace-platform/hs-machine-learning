"""What the homepage price reference pre-fills, computed from the training data and packed into price_model.pkl.

Per category: the most common / median value of every field (Core field names, as hs-ai-service expects them).
Per ward: its name and position = the average coordinates of its listings. No map service is called.
"""
import pandas as pd

CATEGORIES = ["ROOM", "APARTMENT", "HOUSE"]
# The lab trains on simulated listings; change this to "real" once the training data is real so the UI stops saying "simulated".
DATA_NOTE = "simulated"
NUMBER_COLUMNS = ["bedroom_count", "bathroom_count", "max_occupants", "land_area_m2", "total_floors",
                  "frontage_width_m", "floor_number", "building_total_floors"]
LABEL_COLUMNS = ["furnishing_status", "restroom_type", "kitchen_type", "balcony_type", "parking_policy",
                 "has_garage", "has_rooftop", "has_window", "has_mezzanine"]


def plain(value):
    """JSON/pickle-safe value: NaN -> None, numpy scalars -> python."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return None
    return value.item() if hasattr(value, "item") else value


def typical_unit(rows: pd.DataFrame) -> dict:
    """One typical unit of a category: median of numbers, most common label, amenities present in half the rows."""
    unit = {c: plain(pd.to_numeric(rows[c], errors="coerce").median()) for c in NUMBER_COLUMNS}
    unit.update({c: plain(rows[c].mode().iloc[0]) if rows[c].notna().any() else None for c in LABEL_COLUMNS})
    counts = rows["amenities"].fillna("").str.split(";").explode().value_counts()
    unit["amenities"] = sorted(a for a, n in counts.items() if a and n >= len(rows) / 2)
    unit["area_m2"] = int(round(float(rows["area_m2"].median())))
    return unit


def category_defaults(df: pd.DataFrame) -> dict:
    return {c: typical_unit(df[df["category"] == c]) for c in CATEGORIES}


def ward_positions(df: pd.DataFrame) -> dict:
    """ward_code -> {name, lat, lon}: every ward that has listings, including the ones held out of training (the model prices by position)."""
    return {str(code): {"name": rows["ward"].iloc[0], "lat": round(float(rows["lat"].mean()), 6),
                        "lon": round(float(rows["lon"].mean()), 6)} for code, rows in df.groupby("ward_code")}


def input_ranges(df: pd.DataFrame) -> dict:
    """[min, max] of area, bedrooms and bathrooms the model has seen, per category. Outside them the forest only copies its nearest examples."""
    return {c: {col: [plain(df[df["category"] == c][col].min()), plain(df[df["category"] == c][col].max())]
                for col in ("area_m2", "bedroom_count", "bathroom_count")} for c in CATEGORIES}
