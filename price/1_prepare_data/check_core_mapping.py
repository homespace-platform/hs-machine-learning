"""Compare the columns of listings.csv with the columns Core really writes (taken from the INSERTs in the reference SQL template, read only).

Run: uv run python price/1_prepare_data/check_core_mapping.py
"""
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
REFERENCE_SQL = ROOT / "price/1_prepare_data/template/listings_seed_hcm.sql"
TABLES = ["listings", "listing_addresses", "listing_house_details", "listing_apartment_details",
          "listing_room_details", "listing_charges", "listing_amenities", "listing_furnishing_assets"]


def reference_columns() -> dict[str, list[str]]:
    sql = REFERENCE_SQL.read_text("utf-8")
    out = {}
    for table in TABLES:
        m = re.search(rf"INSERT INTO {table}\s*\((.*?)\)\s*(?:SELECT|VALUES|WITH)", sql, re.S | re.I)
        out[table] = [c.strip() for c in m.group(1).split(",")] if m else []
    return out


# CSV column -> (table, Core column). A CSV column that is not listed here is lab-only.
CSV_TO_CORE = {
    "category": ("listings", "category"), "area_m2": ("listings", "area_m2"), "price": ("listings", "price_amount"),
    "price_unit": ("listings", "price_unit"), "lat": ("listing_addresses", "latitude"), "lon": ("listing_addresses", "longitude"),
    "ward_code": ("listing_addresses", "ward_id"), "ward": ("listing_addresses", "ward"),
    "land_area_m2": ("listing_house_details", "land_area_m2"), "total_floors": ("listing_house_details", "total_floors"),
    "frontage_width_m": ("listing_house_details", "frontage_width_m"), "has_garage": ("listing_house_details", "has_garage"),
    "has_rooftop": ("listing_house_details", "has_rooftop"),
    "bedroom_count": ("listing_house_details", "bedroom_count"), "bathroom_count": ("listing_house_details", "bathroom_count"),
    "max_occupants": ("listing_house_details", "max_occupants"), "furnishing_status": ("listing_house_details", "furnishing_status"),
    "floor_number": ("listing_apartment_details", "floor_number"), "building_total_floors": ("listing_apartment_details", "building_total_floors"),
    "restroom_type": ("listing_room_details", "restroom_type"), "kitchen_type": ("listing_room_details", "kitchen_type"),
    "has_window": ("listing_room_details", "has_window"), "balcony_type": ("listing_room_details", "balcony_type"),
    "has_mezzanine": ("listing_room_details", "has_mezzanine"), "parking_policy": ("listing_room_details", "parking_policy"),
    "amenities": ("listing_amenities", "amenity_id"),
}


def main() -> None:
    cols = reference_columns()
    csv = pd.read_csv(ROOT / "price/data/listings.csv", nrows=1).columns
    covered = {(t, c) for t, c in CSV_TO_CORE.values()}
    for csv_col, (t, c) in CSV_TO_CORE.items():
        if csv_col not in csv:
            print("MISSING IN CSV:", csv_col)
        if c not in cols[t]:
            print(f"WRONG MAPPING: {csv_col} -> {t}.{c} is not in the reference INSERT")
    print("Lab-only CSV columns (not in Core):", [c for c in csv if c not in CSV_TO_CORE])
    for t, cs in cols.items():
        miss = [c for c in cs if (t, c) not in covered]
        print(f"\n{t}: {len(cs) - len(miss)}/{len(cs)} Core columns are in the CSV")
        print("  not in CSV:", ", ".join(miss) or "(all covered)")


if __name__ == "__main__":
    main()
