"""Turn one listing into the numbers the model needs. Shared by training and (later) hs-ai-service.

Column names = Core field names. Every field here exists in the listing form, so it is already filled in when the price is suggested.
The ward name is deliberately NOT a feature: a ward with no listings can still be priced from its coordinates.
"""
import pandas as pd

FURNISH_ORDER = {"UNFURNISHED": 0, "BASIC": 1, "PARTIALLY_FURNISHED": 2, "FULLY_FURNISHED": 3, "LUXURY": 4}
CATEGORIES = ["ROOM", "APARTMENT", "HOUSE"]
NUMERIC = ["area_m2", "bedroom_count", "bathroom_count", "max_occupants", "lat", "lon", "dist_center_km",
           "land_area_m2", "total_floors", "frontage_width_m", "floor_number", "building_total_floors"]
BOOLEAN = ["has_garage", "has_rooftop", "has_window", "has_mezzanine"]
FEATURES = (NUMERIC + ["furnishing_level", "amenity_count", "has_elevator", "has_air_conditioner", "has_swimming_pool"]
            + BOOLEAN + ["restroom_private", "kitchen_private", "balcony_private", "parking_paid"]
            + [f"cat_{c}" for c in CATEGORIES])


def featurize(df: pd.DataFrame) -> pd.DataFrame:
    x = pd.DataFrame(index=df.index)
    for c in NUMERIC:
        x[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)  # field not applicable to this category -> 0
    for c in BOOLEAN:
        x[c] = df[c].map(lambda v: 1 if v in (True, "True", "true") else 0)
    x["furnishing_level"] = df["furnishing_status"].map(FURNISH_ORDER)
    am = df["amenities"].fillna("")
    x["amenity_count"] = am.map(lambda s: len([a for a in s.split(";") if a]))
    x["has_elevator"], x["has_air_conditioner"], x["has_swimming_pool"] = (
        am.str.contains(k).astype(int) for k in ("ELEVATOR", "AIR_CONDITIONER", "SWIMMING_POOL"))
    x["restroom_private"] = (df["restroom_type"] == "PRIVATE").astype(int)
    x["kitchen_private"] = (df["kitchen_type"] == "PRIVATE").astype(int)
    x["balcony_private"] = (df["balcony_type"] == "PRIVATE").astype(int)
    x["parking_paid"] = (df["parking_policy"] == "PAID").astype(int)
    for c in CATEGORIES:
        x[f"cat_{c}"] = (df["category"] == c).astype(int)
    return x[FEATURES]
