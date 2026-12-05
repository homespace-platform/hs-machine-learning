import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

path = Path(__file__).parents[1] / "price/1_prepare_data/prepare_listings_sql.py"
spec = importlib.util.spec_from_file_location("bsql", path)
b = importlib.util.module_from_spec(spec); spec.loader.exec_module(b)


def test_allocate_counts_sparse_and_total():
    rng = np.random.default_rng(1)
    out = b.allocate(["A", "B", "C", "S"], 33, {"S"}, rng)
    assert len(out) == 33 and out.count("S") == 3 and out.count("A") == 10 and out.count("B") == 10 and out.count("C") == 10


def test_street_name_adds_prefix_once():
    assert b.street_name("Lê Lợi") == "Đường Lê Lợi"
    assert b.street_name("Đường Lê Lợi") == "Đường Lê Lợi"
    assert b.street_name("Quốc lộ 22") == "Quốc lộ 22"


@pytest.mark.skipif(not b.TEMPLATE.exists(), reason="template missing")
def test_render_replaces_template_pieces_and_keeps_structure():
    wards = pd.DataFrame([{"zone": "central", "ward_code": "1", "ward": "Phường Bến Thành", "lat": 10.77, "lon": 106.69}])
    streets = pd.DataFrame([{"ward_code": "1", "street": "Lê Lợi", "lat": 10.771, "lon": 106.698}])
    bands = pd.read_csv(b.ROOT / "price/0_market/price_bands.csv")
    addresses = b.build_addresses("central", ["Phường Bến Thành"] * 15, wards, streets, np.random.default_rng(1))
    catalog = [{"city_id": "12", "city": b.CITY, "ward_id": "1", "ward": "Phường Bến Thành"}]
    sql = b.render(b.TEMPLATE.read_text("utf-8"), "central", addresses, catalog, bands, wards)
    assert "<> 15\n" in sql and "homespace-ml-central-v1-charge-" in sql and "hs_ml_zone_price" in sql
    assert "NEARBY SNAPSHOT" not in sql and "TomTom" not in sql
    assert "jfif" not in sql and "public/seed/" in sql and "m.active IS TRUE)<>10" in sql  # 10 S3 seed images per listing
    assert "('house/house01', 'webp')" in sql and "('room/room02', 'jpg')" in sql
    assert sql.count("INSERT INTO listing_room_details") == 1  # table structure is kept as in the template
    assert len({a["id"] for a in addresses}) == 15
