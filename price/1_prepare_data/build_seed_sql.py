"""Bước 6: sinh 3 file SQL seed (trung tâm / vành đai / ngoại thành) từ khuôn hs-infra/postgres/seed/listings_seed_hcm.sql.

Khuôn chỉ được ĐỌC. Mọi bảng, cột, quy tắc và bộ kiểm tra của seed gốc được giữ nguyên, nên cấu trúc không lệch Core.
Chỉ thay 5 thứ:
  1. Danh sách địa chỉ (đường thật lấy từ OpenStreetMap, tọa độ dịch ngẫu nhiên ~30 m quanh điểm trên đường).
  2. Danh mục phường (mã phường của Vietmap, đúng như web đang dùng).
  3. Công thức giá: đơn giá/m² theo vùng x diện tích x nội thất x đặc điểm x khoảng cách trung tâm x nhiễu (xác định theo n).
  4. Các số 300/100 (số tin) theo từng file.
  5. Bỏ phần nearby (chỉ có dữ liệu cho Gò Vấp) và đổi tiền tố ID để 3 file không ghi đè lên nhau hay lên seed gốc.
Số tin mỗi file phải chia hết cho 15, vì khuôn xoay vòng 5 nhà / 5 căn hộ / 5 phòng theo n.

Chạy: uv run python price/1_prepare_data/build_seed_sql.py
"""
import json
import re
import uuid
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT.parent / "hs-infra/postgres/seed/listings_seed_hcm.sql"
OUT_DIR = ROOT / "price/data/seed_sql"
TOTALS = {"central": 900, "ring": 1350, "outer": 750}  # chia hết cho 15
SPARSE_POINTS = 3  # phường "ít dữ liệu" cố ý chỉ có 3 tin
SPARSE = {"Xã Cần Giờ", "Xã Củ Chi", "Phường Tân Sơn Nhất"}
CITY, CITY_ID = "Thành phố Hồ Chí Minh", "12"
STREET_PREFIX = re.compile(r"^(Đường|Phố|Hẻm|Quốc lộ|Tỉnh lộ|Đại lộ|Xa lộ|Cầu|Đại Lộ)\b")
NAMESPACE = uuid.UUID("6f1c2d3e-0000-4000-8000-00000000ab12")


def allocate(wards: list[str], total: int, sparse: set[str], rng) -> list[str]:
    """Danh sách tên phường, mỗi phần tử là một tin; phường 'ít dữ liệu' 3 tin, còn lại chia đều; trộn thứ tự."""
    few = [w for w in wards if w in sparse]
    many = [w for w in wards if w not in sparse]
    rest = total - SPARSE_POINTS * len(few)
    out = [w for w in few for _ in range(SPARSE_POINTS)]
    for i, w in enumerate(many):
        out += [w] * (rest // len(many) + (1 if i < rest % len(many) else 0))
    assert len(out) == total
    rng.shuffle(out)
    return out


def street_name(raw: str) -> str:
    return raw if STREET_PREFIX.match(raw) else f"Đường {raw}"


def build_addresses(zone: str, assignment: list[str], wards: pd.DataFrame, streets: pd.DataFrame, rng) -> list[dict]:
    by_ward = {code: g for code, g in streets.groupby("ward_code")}
    info = wards.set_index("ward")
    rows = []
    for i, ward in enumerate(assignment, start=1):
        code = info.loc[ward, "ward_code"]
        s = by_ward[code].iloc[int(rng.integers(len(by_ward[code])))]
        street = street_name(s["street"])
        lat, lon = round(float(s["lat"] + rng.normal(0, 0.0003)), 7), round(float(s["lon"] + rng.normal(0, 0.0003)), 7)
        rows.append({
            "id": str(uuid.uuid5(NAMESPACE, f"{zone}-{i}")), "refId": None, "display": f"{street}, {ward}, {CITY}",
            "name": street, "houseNumber": None, "street": street, "address": f"{ward}, {CITY}", "cityId": CITY_ID,
            "city": CITY, "districtId": None, "district": None, "wardId": None, "ward": ward,
            "latitude": lat, "longitude": lon,
            "addressNote": "Điểm tham chiếu gần đúng trên tuyến đường; không xác định số nhà hoặc thửa đất.",
            "coordinateAccuracy": "approximate_from_osm_street_reference", "locationType": "street_reference_point",
            "source": "Tên đường và tọa độ tham chiếu: © OpenStreetMap contributors (ODbL); dịch ngẫu nhiên ~30 m.",
            "pointIndex": i, "resolvedAt": None, "version": 0, "active": True,
            "createdAt": "2026-11-30T00:00:00Z", "createdBy": None, "updatedAt": "2026-11-30T00:00:00Z", "updatedBy": None,
        })
    return rows


def replace_once(text: str, old: str, new: str, label: str) -> str:
    assert text.count(old) == 1, f"khuôn thay đổi, không tìm thấy đúng 1 chỗ: {label} ({text.count(old)})"
    return text.replace(old, new)


def between(text: str, start: str, end: str, new: str, label: str) -> str:
    a, b = text.index(start), text.index(end) + len(end)
    assert text.count(start) == 1 and a < b, label
    return text[:a] + new + text[b:]


def price_sql(bands: pd.DataFrame) -> str:
    # Subquery dùng specifications.<cột> vì trong subquery 'category'/'ward' sẽ trỏ vào bảng zone.
    noise = "+".join(f"get_byte(decode(md5('hs-ml-noise-' || n::text), 'hex'), {i})" for i in range(4))
    return f"""(round((
           (SELECT z.ppm FROM hs_ml_zone_price z WHERE z.ward = specifications.ward_name AND z.category = specifications.category)
           * area_m2
           * (1 + CASE furnishing_status WHEN 'BASIC' THEN 0.05 WHEN 'PARTIALLY_FURNISHED' THEN 0.10
                  WHEN 'FULLY_FURNISHED' THEN 0.18 WHEN 'LUXURY' THEN 0.30 ELSE 0 END)
           * CASE category
               WHEN 'ROOM' THEN (CASE WHEN room_restroom_type = 'PRIVATE' THEN 1.08 ELSE 1 END)
                    * (CASE WHEN room_has_window THEN 1 ELSE 0.92 END) * (CASE WHEN room_has_mezzanine THEN 1.05 ELSE 1 END)
                    * (CASE WHEN room_balcony_type = 'PRIVATE' THEN 1.04 ELSE 1 END)
               WHEN 'APARTMENT' THEN 1 + 0.004 * apartment_floor
               ELSE (CASE WHEN house_has_garage THEN 1.06 ELSE 1 END) * (1 + 0.015 * (house_frontage - 4)) END
           * (0.75 + 0.5 * exp(-sqrt(power((latitude - 10.7721) * 111.0, 2)
                  + power((longitude - 106.698) * 111.0 * cos(radians(10.7721)), 2)) / 8))
           * exp(0.10 * (({noise} - 510) / 147.2))
           * CASE WHEN get_byte(decode(md5('hs-ml-outlier-' || n::text), 'hex'), 0) < 5
                  THEN (CASE WHEN get_byte(decode(md5('hs-ml-outlier-' || n::text), 'hex'), 1) % 2 = 0 THEN 0.5 ELSE 1.8 END)
                  ELSE 1 END
         ) / 50000) * 50000)::numeric(18,2) AS price_amount,"""


def render(template: str, zone: str, addresses: list[dict], catalog: list[dict], bands: pd.DataFrame, zone_wards: pd.DataFrame) -> str:
    n = len(addresses)
    assert n % 15 == 0, "số tin phải chia hết cho 15"
    sql = template
    sql = between(sql, "-- BEGIN SEED ADDRESS JSON", "-- END SEED ADDRESS JSON", (
        "-- BEGIN SEED ADDRESS JSON (generated by hs-machine-learning-lab)\n"
        "CREATE TEMP TABLE hs_seed_address_json ON COMMIT DROP AS\n"
        "SELECT value AS data FROM jsonb_array_elements($hs_seed_addresses$\n[\n"
        + ",\n".join(json.dumps(r, ensure_ascii=False) for r in addresses)
        + "\n]\n$hs_seed_addresses$::jsonb);\n-- END SEED ADDRESS JSON"), "address block")
    sql = between(sql, "-- BEGIN SEED ADMINISTRATIVE CATALOG", "-- END SEED ADMINISTRATIVE CATALOG", (
        "-- BEGIN SEED ADMINISTRATIVE CATALOG (generated by hs-machine-learning-lab)\n"
        "-- Mã phường Vietmap admin_new, cùng snapshot với hs-web-app/data/vietmap.\n"
        "CREATE TEMP TABLE hs_seed_ward_catalog ON COMMIT DROP AS\n"
        "SELECT * FROM jsonb_to_recordset($hs_seed_wards$" + json.dumps(catalog, ensure_ascii=False) + "$hs_seed_wards$::jsonb)\n"
        "    AS w(city_id text, city text, ward_id text, ward text);\n-- END SEED ADMINISTRATIVE CATALOG"), "catalog block")
    sql = between(sql, "-- BEGIN SEED NEARBY SNAPSHOT", "-- END SEED NEARBY SNAPSHOT",
                  "-- Nearby bị bỏ: dữ liệu tiện ích xung quanh chỉ có cho khu Gò Vấp.", "nearby block")
    # 1. Bảng đơn giá theo phường x loại, dựng trước hs_seed_rows.
    ppm = bands[bands["zone"] == zone].set_index("category")["vnd_per_m2"]
    values = ",\n    ".join(f"('{w}', '{c}', {ppm[c]})" for w in zone_wards["ward"] for c in ("ROOM", "APARTMENT", "HOUSE"))
    sql = replace_once(sql, "CREATE TEMP TABLE hs_seed_rows ON COMMIT DROP AS",
                       f"CREATE TEMP TABLE hs_ml_zone_price(ward, category, ppm) ON COMMIT DROP AS VALUES\n    {values};\n\n"
                       "CREATE TEMP TABLE hs_seed_rows ON COMMIT DROP AS", "hs_seed_rows")
    # 2. Công thức giá.
    pattern = re.compile(r"\(CASE category\n\s+WHEN 'HOUSE' THEN round\(\(4000000.*?END\)::numeric\(18,2\) AS price_amount,", re.S)
    assert len(pattern.findall(sql)) == 1, "khuôn thay đổi: không tìm thấy công thức giá"
    sql = pattern.sub(lambda _: price_sql(bands), sql)
    # 3. Các số lượng và tiền tố ID.
    for old, new, label in [
        ("(SELECT count(*) FROM hs_seed_addresses) <> 300", f"(SELECT count(*) FROM hs_seed_addresses) <> {n}", "count 1"),
        ("count(DISTINCT address_id) FROM hs_seed_addresses) <> 300", f"count(DISTINCT address_id) FROM hs_seed_addresses) <> {n}", "count 2"),
        ("count(DISTINCT n) FROM hs_seed_addresses) <> 300", f"count(DISTINCT n) FROM hs_seed_addresses) <> {n}", "count 3"),
        ("n NOT BETWEEN 1 AND 300", f"n NOT BETWEEN 1 AND {n}", "range"),
        ("JSON phải có đúng 300 ID", f"JSON phải có đúng {n} ID", "msg 1"),
        ("'DEMO 300 điểm tọa độ gần đúng từ JSON người dùng'", f"'DEMO ML giá thuê - vùng {zone}'", "status reason"),
        ("WHERE l.active AND l.status='PUBLISHED') <> 300", f"WHERE l.active AND l.status='PUBLISHED') <> {n}", "published"),
        ("WHERE a.active) <> 300 THEN", f"WHERE a.active) <> {n} THEN", "addresses"),
        ("Phải có 300 listing và 300 listing_addresses.", f"Phải có {n} listing và {n} listing_addresses.", "msg 2"),
        ("WHERE (SELECT count(*) FROM hs_seed_rows s WHERE s.category=c.category) <> 100)", f"WHERE (SELECT count(*) FROM hs_seed_rows s WHERE s.category=c.category) <> {n // 3})", "per category"),
        ("Phải có đúng 100 tin mỗi loại hình.", f"Phải có đúng {n // 3} tin mỗi loại hình.", "msg 3"),
    ]:
        sql = replace_once(sql, old, new, label)
    sql = sql.replace("homespace-govap-300", f"homespace-ml-{zone}")
    sql = re.sub(r"\A.*?(?=^BEGIN;)", (
        f"-- HomeSpace: {n} listing DEMO cho bài toán gợi ý giá thuê, vùng {zone}. Sinh bởi hs-machine-learning-lab\n"
        "-- (price/1_prepare_data/build_seed_sql.py) từ khuôn listings_seed_hcm.sql; cấu trúc, quy tắc và kiểm tra giữ nguyên.\n"
        "-- Tên đường và tọa độ tham chiếu: © OpenStreetMap contributors (ODbL). Giá là dữ liệu mô phỏng.\n"
        "-- Chạy lại là upsert theo cùng ID; không xóa tin thật hay seed khác. Chỉ dùng local/dev.\n\n"), sql, count=1, flags=re.S | re.M)
    for leftover in ("govap", "DEMO 300", "addresses) <> 300", "PUBLISHED') <> 300", "AND 300", "đúng 100", "TomTom", "hs_seed_nearby"):
        assert leftover not in sql, f"còn sót {leftover!r}: " + sql[max(0, sql.index(leftover) - 80): sql.index(leftover) + 40]
    return sql


def main() -> None:
    template = TEMPLATE.read_text("utf-8")
    wards = pd.read_csv(ROOT / "price/0_market/wards.csv", dtype={"ward_code": str})
    streets = pd.read_csv(ROOT / "price/0_market/streets.csv", dtype={"ward_code": str})
    bands = pd.read_csv(ROOT / "price/0_market/price_bands.csv")
    have = set(streets["ward_code"])
    skipped = wards[~wards["ward_code"].isin(have)]
    wards = wards[wards["ward_code"].isin(have)]
    if len(skipped):
        print("BỎ QUA (chưa có tên đường):", ", ".join(skipped["ward"]))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2026)
    for zone, total in TOTALS.items():
        zw = wards[wards["zone"] == zone]
        assignment = allocate(list(zw["ward"]), total, SPARSE, rng)
        addresses = build_addresses(zone, assignment, wards, streets, rng)
        catalog = [{"city_id": CITY_ID, "city": CITY, "ward_id": r.ward_code, "ward": r.ward} for r in zw.itertuples()]
        sql = render(template, zone, addresses, catalog, bands, zw)
        path = OUT_DIR / f"listings_seed_ml_{zone}.sql"
        path.write_text(sql, "utf-8")
        print(f"OK {zone}: {total} tin, {zw['ward'].nunique()} phường -> {path}")


if __name__ == "__main__":
    main()
