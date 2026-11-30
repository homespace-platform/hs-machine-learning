import importlib.util
import json
from pathlib import Path

import pandas as pd

spec = importlib.util.spec_from_file_location("defaults", Path(__file__).parents[1] / "price/2_model/defaults.py")
defaults = importlib.util.module_from_spec(spec); spec.loader.exec_module(defaults)


def listings() -> pd.DataFrame:
    rows = []
    for category in ("ROOM", "APARTMENT", "HOUSE"):
        for i in range(4):
            rows.append({"ward_code": 1, "ward": "Phuong A", "category": category, "lat": 10.78 + i / 1000, "lon": 106.70,
                         "area_m2": 20 + i, "bedroom_count": 1, "bathroom_count": 1, "max_occupants": 2, "land_area_m2": None,
                         "total_floors": None, "frontage_width_m": None, "floor_number": 5, "building_total_floors": 20,
                         "furnishing_status": "BASIC", "restroom_type": "PRIVATE", "kitchen_type": None, "balcony_type": None,
                         "parking_policy": "FREE", "has_garage": False, "has_rooftop": False, "has_window": True,
                         "has_mezzanine": False,
                         "amenities": "AIR_CONDITIONER;ELEVATOR" if i < 3 else "AIR_CONDITIONER"})
    return pd.DataFrame(rows)


def test_defaults_are_the_typical_unit_of_each_category_and_safe_to_store():
    result = defaults.category_defaults(listings())
    assert set(result) == {"ROOM", "APARTMENT", "HOUSE"}
    unit = result["APARTMENT"]
    assert unit["furnishing_status"] == "BASIC" and unit["bedroom_count"] == 1 and unit["area_m2"] == 22  # median of 20..23
    assert unit["amenities"] == ["AIR_CONDITIONER", "ELEVATOR"]  # ELEVATOR is in 3 of 4 rows, a rare one would be left out
    assert unit["land_area_m2"] is None  # not applicable -> None, never NaN
    json.dumps(result, allow_nan=False)  # no NaN or numpy values may reach the model file


def test_ward_positions_average_the_listing_coordinates_and_cover_every_ward():
    result = defaults.ward_positions(listings())
    assert result == {"1": {"name": "Phuong A", "lat": 10.7815, "lon": 106.7}}


def test_input_ranges_are_the_min_and_max_the_model_has_seen_per_category():
    df = listings()
    df.loc[df["category"] == "APARTMENT", "bathroom_count"] = [1, 2, 2, 3]
    result = defaults.input_ranges(df)
    assert result["APARTMENT"]["bathroom_count"] == [1, 3]
    assert result["APARTMENT"]["area_m2"] == [20, 23]
    assert result["ROOM"]["bedroom_count"] == [1, 1]
    json.dumps(result, allow_nan=False)
