"""Generate ~3,000 simulated rental listings around the wards in wards.csv -> price/data/listings.csv.

Column names and enum values match the Core fields (hs-listing-service), checked against price/1_prepare_data/template/listings_seed_hcm.sql.
Price = zone x category price per m2 x area x (furnishing, amenities, category-specific features) x distance-to-centre
factor x lognormal noise, plus ~2% abnormal listings. The random state is fixed, so a rerun gives the same result.
"""
import numpy as np
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CENTER = (10.7721, 106.6980)  # Ben Thanh Market
FURNISH_UPLIFT = {"UNFURNISHED": 0.0, "BASIC": 0.05, "PARTIALLY_FURNISHED": 0.10, "FULLY_FURNISHED": 0.18, "LUXURY": 0.30}
# The 11 Core amenity codes (ListingReferenceSeeds.AMENITIES); PARKING exists only for apartments, rooms get a subset.
AMENITIES = ["WIFI", "AIR_CONDITIONER", "WATER_HEATER", "REFRIGERATOR", "WASHING_MACHINE", "ELEVATOR",
             "PARKING", "SECURITY_24_7", "CAMERA", "SWIMMING_POOL", "GYM"]
ALLOWED = {"ROOM": {"WIFI", "ELEVATOR", "SECURITY_24_7", "CAMERA", "SWIMMING_POOL", "GYM"},
           "APARTMENT": set(AMENITIES), "HOUSE": set(AMENITIES) - {"PARKING"}}
SPARSE = {"Xã Cần Giờ", "Xã Củ Chi", "Phường Tân Sơn Nhất"}  # deliberately few listings, to demo an "area with little data"
DETAIL_COLS = ["land_area_m2", "total_floors", "has_garage", "has_rooftop", "frontage_width_m", "floor_number",
               "building_total_floors", "restroom_type", "kitchen_type", "has_window", "balcony_type",
               "has_mezzanine", "parking_policy"]


def km_to_center(lat, lon):
    dy = (lat - CENTER[0]) * 111.0
    dx = (lon - CENTER[1]) * 111.0 * np.cos(np.radians(CENTER[0]))
    return float(np.hypot(dx, dy))


def listing_details(rng, cat):
    """Return (category-specific details, price factor, area, bedrooms, bathrooms, max occupants)."""
    if cat == "ROOM":
        area = rng.uniform(15, 35)
        d = {"floor_number": int(rng.integers(0, 5)), "restroom_type": str(rng.choice(["PRIVATE", "SHARED"], p=[0.75, 0.25])),
             "kitchen_type": str(rng.choice(["PRIVATE", "SHARED", "NONE"], p=[0.35, 0.35, 0.3])),
             "has_window": bool(rng.random() < 0.8),
             "balcony_type": str(rng.choice(["PRIVATE", "SHARED", "NONE"], p=[0.3, 0.25, 0.45])),
             "has_mezzanine": bool(area >= 20 and rng.random() < 0.33),
             "parking_policy": str(rng.choice(["NONE", "FREE", "PAID"], p=[0.15, 0.6, 0.25]))}
        f = ((1.08 if d["restroom_type"] == "PRIVATE" else 1) * (1 if d["has_window"] else 0.92)
             * (1.05 if d["has_mezzanine"] else 1) * (1.04 if d["balcony_type"] == "PRIVATE" else 1)
             * (1.04 if d["kitchen_type"] == "PRIVATE" else 1))
        return d, f, area, 1, 1, int(max(1, min(3, area // 10)))
    if cat == "APARTMENT":
        area = rng.uniform(30, 110)
        beds = int(rng.integers(0, 4)) if area < 70 else int(rng.integers(1, 4))
        total = int(rng.integers(12, 40))
        floor = int(rng.integers(2, total))
        baths = 1 if beds <= 1 else (2 if area < 105 else 3)
        return {"floor_number": floor, "building_total_floors": total}, 1 + 0.004 * floor, area, beds, baths, max(2, 2 * beds)
    area = rng.uniform(60, 250)  # HOUSE: area_m2 is the floor area
    floors = int(rng.integers(2, 6))
    beds = int(max(2, min(5, 2 + (area - 80) // 65)))
    d = {"land_area_m2": round(area / floors / 0.85, 1), "total_floors": floors, "has_garage": bool(rng.random() < 0.25),
         "has_rooftop": bool(rng.random() < 0.33), "frontage_width_m": round(float(rng.uniform(4, 8)), 1)}
    f = (1.06 if d["has_garage"] else 1) * (1 + 0.015 * (d["frontage_width_m"] - 4))
    return d, f, area, beds, max(2, min(floors, int(np.ceil(beds * 0.75)))), 2 * beds


def generate(total=3000, seed=42) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    wards = pd.read_csv(ROOT / "price/0_market/wards.csv")
    bands = pd.read_csv(ROOT / "price/0_market/price_bands.csv").set_index(["zone", "category"])["vnd_per_m2"]
    dense = wards[~wards["ward"].isin(SPARSE)]
    rows = [w for _, w in wards[wards["ward"].isin(SPARSE)].iterrows() for _ in range(3)]
    rows += [dense.iloc[i] for i in rng.choice(len(dense), size=total - len(rows))]
    out = []
    for i, w in enumerate(rows):
        cat = str(rng.choice(["ROOM", "APARTMENT", "HOUSE"], p=[0.40, 0.35, 0.25]))
        detail, factor, area, beds, baths, occupants = listing_details(rng, cat)
        furn = str(rng.choice(list(FURNISH_UPLIFT), p=[0.2, 0.25, 0.2, 0.25, 0.1]))
        amenities = [a for a in AMENITIES if a in ALLOWED[cat] and rng.random() < 0.3]
        # random offset of ~600 m around the ward centre; no invented house numbers
        lat, lon = w["lat"] + rng.normal(0, 0.0035), w["lon"] + rng.normal(0, 0.0035)
        d = km_to_center(lat, lon)
        price = (bands[(w["zone"], cat)] * area * (1 + FURNISH_UPLIFT[furn]) * (1 + 0.02 * len(amenities)) * factor
                 * (0.75 + 0.5 * np.exp(-d / 8)) * rng.lognormal(0, 0.10))
        outlier = bool(rng.random() < 0.02)
        if outlier:
            price *= rng.choice([0.5, 1.8])
        row = {"id": i + 1, "zone": w["zone"], "ward_code": w["ward_code"], "ward": w["ward"], "category": cat,
               "area_m2": round(area, 1), "bedroom_count": beds, "bathroom_count": baths, "max_occupants": occupants,
               "furnishing_status": furn, "amenities": ";".join(amenities),
               "price_unit": "ROOM_MONTH" if cat == "ROOM" else "MONTH",
               "lat": round(lat, 6), "lon": round(lon, 6), "dist_center_km": round(d, 2)}
        row.update({c: detail.get(c) for c in DETAIL_COLS})
        row.update({"is_outlier": outlier, "price": int(round(price / 50000) * 50000)})
        out.append(row)
    return pd.DataFrame(out)


if __name__ == "__main__":
    df = generate()
    path = ROOT / "price/data/listings.csv"
    df.to_csv(path, index=False, encoding="utf-8")
    print(f"OK {len(df)} listings -> {path}")
    print(df.groupby(["zone", "category"])["price"].median().unstack().round(-4))
