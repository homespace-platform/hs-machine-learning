import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parents[1] / "price/2_model"))
import defaults


def listings() -> pd.DataFrame:
    rows = []
    for category in ("ROOM", "APARTMENT", "HOUSE"):
        for i in range(4):
            rows.append({"ward_code": 1, "ward": "Phuong A", "category": category, "lat": 10.78 + i / 1000, "lon": 106.70,
                         "area_m2": 20 + i, "furnishing_status": "BASIC"})
    return pd.DataFrame(rows)


def test_defaults_are_the_typical_unit_of_each_category_and_safe_to_store():
    result = defaults.category_defaults(listings())
    assert set(result) == {"ROOM", "APARTMENT", "HOUSE"}
    assert result["APARTMENT"] == {"area_m2": 22, "furnishing_status": "BASIC"}
    json.dumps(result, allow_nan=False)


def test_ward_positions_and_counts():
    result = defaults.ward_positions(listings())
    assert result == {"1": {"name": "Phuong A", "lat": 10.7815, "lon": 106.7,
                           "samples": {"ROOM": 4, "APARTMENT": 4, "HOUSE": 4}}}


def test_input_ranges_are_the_min_and_max_the_model_has_seen_per_category():
    result = defaults.input_ranges(listings())
    assert result["APARTMENT"] == {"area_m2": [20, 23], "furnishing_status": ["BASIC"]}
    json.dumps(result, allow_nan=False)
