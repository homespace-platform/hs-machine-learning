"""Get the centre of ~30 representative wards/communes of the 3 price zones from OpenStreetMap (Nominatim).

Ward codes come from the Vietmap catalog of hs-web-app (read only), so they match Core.
Output: price/0_market/wards.csv. A ward that is not found, or lies outside HCMC, is skipped; coordinates are never invented.
Data (c) OpenStreetMap contributors (ODbL).
"""
import json
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "price" / "0_market" / "ward.json"  # copy of hs-web-app/data/vietmap/ward.json
OUT = ROOT / "price" / "0_market" / "wards.csv"
HCM_CITY_ID = "12"
# Bounding box of HCMC (after the merger the catalog also holds Binh Duong / Vung Tau; only the old HCMC part is wanted)
LAT, LON = (10.35, 11.20), (106.35, 107.05)

ZONES = {
    "central": ["Sài Gòn", "Bến Thành", "Tân Định", "Cầu Ông Lãnh", "Bàn Cờ", "Nhiêu Lộc",
                "Phú Nhuận", "Cầu Kiệu", "Gia Định"],
    "ring": ["Gò Vấp", "An Nhơn", "Hạnh Thông", "Tân Bình", "Bảy Hiền", "Tân Sơn Nhất", "Thủ Đức",
             "An Khánh", "Tăng Nhơn Phú", "Tân Thuận", "Hiệp Bình", "Linh Xuân", "Bình Tân"],
    "outer": ["Bình Chánh", "Hóc Môn", "Củ Chi", "Bà Điểm", "Nhà Bè", "Tân Nhựt",
              "Xuân Thới Sơn", "Cần Giờ", "Hiệp Phước", "Đông Thạnh"],
}


def main() -> None:
    wards = {w["name_with_type"]: w for w in json.loads(CATALOG.read_text("utf-8")).values()
             if w["parent_code"] == HCM_CITY_ID}
    session = requests.Session()
    session.headers["User-Agent"] = "hs-lab-ml-student-project"
    rows, missing = [], []
    for zone, names in ZONES.items():
        for name in names:
            ward = wards.get(f"Phường {name}") or wards.get(f"Xã {name}")
            if ward is None:
                missing.append((zone, name, "not in the catalog"))
                continue
            time.sleep(1.1)  # Nominatim policy: at most 1 request per second
            hits = session.get("https://nominatim.openstreetmap.org/search", timeout=20, params={
                "q": f"{ward['name']}, Thành phố Hồ Chí Minh, Việt Nam", "format": "json", "limit": 3,
            }).json()
            hit = next((h for h in hits if LAT[0] <= float(h["lat"]) <= LAT[1] and LON[0] <= float(h["lon"]) <= LON[1]), None)
            if hit is None:
                missing.append((zone, name, "not found in OSM"))
                continue
            rows.append({"zone": zone, "ward_code": ward["code"], "ward": ward["name_with_type"],
                         "lat": round(float(hit["lat"]), 7), "lon": round(float(hit["lon"]), 7),
                         "osm_name": hit["display_name"][:120]})
    pd.DataFrame(rows).to_csv(OUT, index=False, encoding="utf-8")
    print(f"OK {len(rows)} wards -> {OUT}")
    for m in missing:
        print("SKIPPED", m)


if __name__ == "__main__":
    main()
