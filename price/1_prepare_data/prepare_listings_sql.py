"""Build 3 listing SQL files (central / ring / outer zone) from the template price/1_prepare_data/template/listings_seed_hcm.sql (copied from the old hs-infra seed).

The template is only READ. Every table, column, rule and check of the original template is kept, so the structure cannot drift from Core.
Only 5 things are replaced:
  1. The address list (real street names from OpenStreetMap, coordinates shifted ~30 m at random around a point on the street).
  2. The ward catalog (Vietmap ward codes, exactly what the web app uses).
  3. The price formula: zone price/m2 x area x furnishing x features x distance to the centre x noise (deterministic in n).
  4. The 300/100 counters (listing counts) for each file.
  5. The nearby part is dropped (data exists only for Go Vap) and the ID prefix changes, so the 3 files never overwrite each
     other or the original data.
The number of listings per file must be divisible by 15, because the template cycles 5 houses / 5 apartments / 5 rooms by n.

Run: uv run python price/1_prepare_data/prepare_listings_sql.py
"""
import json
import re
import uuid
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "price/1_prepare_data/template/listings_seed_hcm.sql"
OUT_DIR = ROOT / "price/data/prepared_sql"
TOTALS = {"central": 900, "ring": 1350, "outer": 750}  # divisible by 15
SPARSE_POINTS = 3  # "sparse" wards deliberately get only 3 listings
SPARSE = {"Xã Cần Giờ", "Xã Củ Chi", "Phường Tân Sơn Nhất"}
CITY, CITY_ID = "Thành phố Hồ Chí Minh", "12"
STREET_PREFIX = re.compile(r"^(Đường|Phố|Hẻm|Quốc lộ|Tỉnh lộ|Đại lộ|Xa lộ|Cầu|Đại Lộ)\b")
NAMESPACE = uuid.UUID("6f1c2d3e-0000-4000-8000-00000000ab12")


def allocate(wards: list[str], total: int, sparse: set[str], rng) -> list[str]:
    """Ward names, one per listing: sparse wards get 3 listings, the rest share the remainder evenly; order shuffled."""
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
            # Shown in the Vietnamese web UI, so it stays Vietnamese: "Approximate reference point on the street; no house number or parcel."
            "addressNote": "Điểm tham chiếu gần đúng trên tuyến đường; không xác định số nhà hoặc thửa đất.",
            "coordinateAccuracy": "approximate_from_osm_street_reference", "locationType": "street_reference_point",
            "source": "Street name and reference coordinates: (c) OpenStreetMap contributors (ODbL); shifted ~30 m at random.",
            "pointIndex": i, "resolvedAt": None, "version": 0, "active": True,
            "createdAt": "2026-11-30T00:00:00Z", "createdBy": None, "updatedAt": "2026-11-30T00:00:00Z", "updatedBy": None,
        })
    return rows


def replace_once(text: str, old: str, new: str, label: str) -> str:
    assert text.count(old) == 1, f"template changed, expected exactly 1 match for: {label} (found {text.count(old)})"
    return text.replace(old, new)


def between(text: str, start: str, end: str, new: str, label: str) -> str:
    a, b = text.index(start), text.index(end) + len(end)
    assert text.count(start) == 1 and a < b, label
    return text[:a] + new + text[b:]


def price_sql(bands: pd.DataFrame) -> str:
    # The subquery uses specifications.<column> because inside it 'category'/'ward' would refer to the zone table.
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


S3_BASE = "https://homespace-production-files.s3.ap-southeast-1.amazonaws.com/"
IMAGES_DIR = ROOT / "price/data/images"  # mirrors s3://<bucket>/public/seed/
IMAGES_PER_SET = 10


def image_sets() -> dict[str, str]:
    """Set folder -> file extension, read from disk so the SQL always matches what was uploaded."""
    sets = {}
    for folder in sorted(p for p in IMAGES_DIR.glob("*/*") if p.is_dir()):
        names = {f.name for f in folder.iterdir()}
        ext = next(iter(names)).rsplit(".", 1)[-1]
        assert ext in ("jpg", "webp") and names == {f"{i}.{ext}" for i in range(1, IMAGES_PER_SET + 1)}, f"bad image set {folder}"
        sets[f"{folder.parent.name}/{folder.name}"] = ext
    return sets


# All 10 images of one of the 5 S3 sets of the listing's category (sets spread round-robin); the cover is random but fixed per listing.
MEDIA_SQL = """-- Demo: 10 S3 images per listing from public/seed/<category>/<set>/1..10.<jpg|webp> (list: price/data/images/README.md).
CREATE TEMP TABLE hs_ml_image_set(folder, ext) ON COMMIT DROP AS VALUES
    """ + ",\n    ".join(f"('{folder}', '{ext}')" for folder, ext in image_sets().items()) + """;

CREATE TEMP TABLE hs_ml_media ON COMMIT DROP AS
SELECT s.n, s.listing_id, s.owner_id, img.i AS media_order, img.i = s.cover AS is_cover, (img.i - s.cover + 10) % 10 AS sort_order,
       'public/seed/' || s.folder || '/' || img.i || '.' || f.ext AS object_key, img.i || '.' || f.ext AS file_name, f.ext
FROM (SELECT r.*, lower(r.category) || '/' || lower(r.category)
               || lpad(((row_number() OVER (PARTITION BY r.category ORDER BY r.n) - 1) % 5 + 1)::text, 2, '0') AS folder,
             get_byte(decode(md5('hs-ml-cover-' || r.n::text), 'hex'), 0) % 10 + 1 AS cover
      FROM hs_seed_rows r) s
JOIN hs_ml_image_set f ON f.folder = s.folder
CROSS JOIN generate_series(1, 10) AS img(i);

INSERT INTO storage_objects (
    id, original_name, object_key, bucket_name, content_type, size_bytes, checksum, extension,
    owner_id, reference_type, reference_id, purpose, visibility, status,
    active, created_at, updated_at, created_by, updated_by
)
SELECT DISTINCT ON (object_key) md5('homespace-seed-s3-object-' || object_key)::uuid::text, file_name, object_key,
       'homespace-production-files', CASE ext WHEN 'jpg' THEN 'image/jpeg' ELSE 'image/' || ext END, 1000000, md5(object_key), ext, owner_id, NULL, NULL,
       'LISTING_IMAGE', 'PUBLIC', 'READY', true, now(), now(), owner_id, owner_id
FROM hs_ml_media ORDER BY object_key, n
ON CONFLICT (id) DO UPDATE SET original_name=excluded.original_name,
    object_key=excluded.object_key, bucket_name=excluded.bucket_name, content_type=excluded.content_type,
    size_bytes=excluded.size_bytes, checksum=excluded.checksum, extension=excluded.extension,
    owner_id=excluded.owner_id, reference_type=excluded.reference_type,
    reference_id=excluded.reference_id, purpose=excluded.purpose,
    visibility=excluded.visibility, status='READY', active=true, updated_at=now(), updated_by=excluded.updated_by;

INSERT INTO listing_media (
    id, listing_id, storage_object_id, media_type, sort_order, is_cover, media_url,
    active, created_at, updated_at, created_by, updated_by
)
SELECT md5('homespace-govap-300-v1-media-' || n::text || '-' || media_order::text)::uuid::text, listing_id::text,
       md5('homespace-seed-s3-object-' || object_key)::uuid::text, 'IMAGE', sort_order, is_cover,
       '""" + S3_BASE + """' || object_key, true, now(), now(), owner_id, owner_id
FROM hs_ml_media
ON CONFLICT (id) DO UPDATE SET listing_id=excluded.listing_id,
    storage_object_id=excluded.storage_object_id, media_type=excluded.media_type,
    sort_order=excluded.sort_order, is_cover=excluded.is_cover, media_url=excluded.media_url,
    active=true, updated_at=now(), updated_by=excluded.updated_by;

"""


# Note: "seed" in the hs_seed_* tables and the BEGIN/END SEED markers below belongs to the template and must match it verbatim.
def render(template: str, zone: str, addresses: list[dict], catalog: list[dict], bands: pd.DataFrame, zone_wards: pd.DataFrame) -> str:
    n = len(addresses)
    assert n % 15 == 0, "the listing count must be divisible by 15"
    sql = template
    sql = between(sql, "-- BEGIN SEED ADDRESS JSON", "-- END SEED ADDRESS JSON", (
        "-- BEGIN SEED ADDRESS JSON (generated by hs-machine-learning)\n"
        "CREATE TEMP TABLE hs_seed_address_json ON COMMIT DROP AS\n"
        "SELECT value AS data FROM jsonb_array_elements($hs_seed_addresses$\n[\n"
        + ",\n".join(json.dumps(r, ensure_ascii=False) for r in addresses)
        + "\n]\n$hs_seed_addresses$::jsonb);\n-- END SEED ADDRESS JSON"), "address block")
    sql = between(sql, "-- BEGIN SEED ADMINISTRATIVE CATALOG", "-- END SEED ADMINISTRATIVE CATALOG", (
        "-- BEGIN SEED ADMINISTRATIVE CATALOG (generated by hs-machine-learning)\n"
        "-- Vietmap admin_new ward codes, same snapshot as hs-web-app/data/vietmap.\n"
        "CREATE TEMP TABLE hs_seed_ward_catalog ON COMMIT DROP AS\n"
        "SELECT * FROM jsonb_to_recordset($hs_seed_wards$" + json.dumps(catalog, ensure_ascii=False) + "$hs_seed_wards$::jsonb)\n"
        "    AS w(city_id text, city text, ward_id text, ward text);\n-- END SEED ADMINISTRATIVE CATALOG"), "catalog block")
    # Images: 10 per listing from the S3 seed sets instead of the template's 3 shared images.
    sql = between(sql, "-- Demo: 3 shared S3 images", "-- BEGIN SEED NEARBY SNAPSHOT", MEDIA_SQL + "-- BEGIN SEED NEARBY SNAPSHOT", "media block")
    sql = between(sql, "-- BEGIN SEED NEARBY SNAPSHOT", "-- END SEED NEARBY SNAPSHOT",
                  "-- Nearby is dropped: nearby-place data exists only for the Go Vap area.", "nearby block")
    # 1. Price table per ward x category, built before hs_seed_rows.
    ppm = bands[bands["zone"] == zone].set_index("category")["vnd_per_m2"]
    values = ",\n    ".join(f"('{w}', '{c}', {ppm[c]})" for w in zone_wards["ward"] for c in ("ROOM", "APARTMENT", "HOUSE"))
    sql = replace_once(sql, "CREATE TEMP TABLE hs_seed_rows ON COMMIT DROP AS",
                       f"CREATE TEMP TABLE hs_ml_zone_price(ward, category, ppm) ON COMMIT DROP AS VALUES\n    {values};\n\n"
                       "CREATE TEMP TABLE hs_seed_rows ON COMMIT DROP AS", "hs_seed_rows")
    # 2. Price formula.
    pattern = re.compile(r"\(CASE category\n\s+WHEN 'HOUSE' THEN round\(\(4000000.*?END\)::numeric\(18,2\) AS price_amount,", re.S)
    assert len(pattern.findall(sql)) == 1, "template changed: price formula not found"
    sql = pattern.sub(lambda _: price_sql(bands), sql)
    # 3. Counters and ID prefix. The Vietnamese strings below are matched verbatim against the template, so they must stay Vietnamese.
    for old, new, label in [
        ("(SELECT count(*) FROM hs_seed_addresses) <> 300", f"(SELECT count(*) FROM hs_seed_addresses) <> {n}", "count 1"),
        ("count(DISTINCT address_id) FROM hs_seed_addresses) <> 300", f"count(DISTINCT address_id) FROM hs_seed_addresses) <> {n}", "count 2"),
        ("count(DISTINCT n) FROM hs_seed_addresses) <> 300", f"count(DISTINCT n) FROM hs_seed_addresses) <> {n}", "count 3"),
        ("n NOT BETWEEN 1 AND 300", f"n NOT BETWEEN 1 AND {n}", "range"),
        ("JSON phải có đúng 300 ID", f"JSON must have exactly {n} IDs", "msg 1"),
        ("'DEMO 300 điểm tọa độ gần đúng từ JSON người dùng'", f"'DEMO ML rental price - zone {zone}'", "status reason"),
        ("WHERE l.active AND l.status='PUBLISHED') <> 300", f"WHERE l.active AND l.status='PUBLISHED') <> {n}", "published"),
        ("WHERE a.active) <> 300 THEN", f"WHERE a.active) <> {n} THEN", "addresses"),
        ("Phải có 300 listing và 300 listing_addresses.", f"Must have {n} listings and {n} listing_addresses.", "msg 2"),
        ("WHERE (SELECT count(*) FROM hs_seed_rows s WHERE s.category=c.category) <> 100)", f"WHERE (SELECT count(*) FROM hs_seed_rows s WHERE s.category=c.category) <> {n // 3})", "per category"),
        ("Phải có đúng 100 tin mỗi loại hình.", f"Must have exactly {n // 3} listings per category.", "msg 3"),
        ("m.active IS TRUE)<>3", "m.active IS TRUE)<>10", "media count"),
        ("3 ảnh/ảnh bìa", "10 ảnh/ảnh bìa", "media msg"),
    ]:
        sql = replace_once(sql, old, new, label)
    sql = sql.replace("homespace-govap-300", f"homespace-ml-{zone}")
    sql = re.sub(r"\A.*?(?=^BEGIN;)", (
        f"-- HomeSpace: {n} DEMO listings for the rental price suggestion, zone {zone}. Generated by hs-machine-learning\n"
        "-- (price/1_prepare_data/prepare_listings_sql.py) from the template listings_seed_hcm.sql; structure, rules and checks are unchanged.\n"
        "-- Street names and reference coordinates: (c) OpenStreetMap contributors (ODbL). Prices are simulated data.\n"
        "-- A rerun upserts by the same IDs; it never deletes real listings or other data sets. Local/dev only.\n\n"), sql, count=1, flags=re.S | re.M)
    for leftover in ("govap", "DEMO 300", "addresses) <> 300", "PUBLISHED') <> 300", "AND 300", "đúng 100", "TomTom", "hs_seed_nearby"):
        assert leftover not in sql, f"leftover {leftover!r}: " + sql[max(0, sql.index(leftover) - 80): sql.index(leftover) + 40]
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
        print("SKIPPED (no street names yet):", ", ".join(skipped["ward"]))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2026)
    for zone, total in TOTALS.items():
        zw = wards[wards["zone"] == zone]
        assignment = allocate(list(zw["ward"]), total, SPARSE, rng)
        addresses = build_addresses(zone, assignment, wards, streets, rng)
        catalog = [{"city_id": CITY_ID, "city": CITY, "ward_id": r.ward_code, "ward": r.ward} for r in zw.itertuples()]
        sql = render(template, zone, addresses, catalog, bands, zw)
        path = OUT_DIR / f"listings_prepared_{zone}.sql"
        path.write_text(sql, "utf-8")
        print(f"OK {zone}: {total} listings, {zw['ward'].nunique()} wards -> {path}")


if __name__ == "__main__":
    main()
