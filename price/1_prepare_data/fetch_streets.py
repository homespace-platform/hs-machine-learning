"""Get real street names around the centre of each ward using OpenStreetMap reverse geocoding (Nominatim).

For each ward, ~16 sample points around the centre are asked "which street is this point on", and the pair
(street, coordinates on the street) is kept.
Output: price/0_market/streets.csv. Safe to rerun: wards already present are skipped. Data (c) OpenStreetMap contributors (ODbL).
"""
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "price/0_market/streets.csv"
SAMPLES = 16


def main() -> None:
    wards = pd.read_csv(ROOT / "price/0_market/wards.csv", dtype={"ward_code": str})
    done = pd.read_csv(OUT, dtype={"ward_code": str}) if OUT.exists() else pd.DataFrame(columns=["ward_code", "street", "lat", "lon"])
    session = requests.Session()
    session.headers["User-Agent"] = "hs-lab-ml-student-project"
    rng = np.random.default_rng(7)
    rows = [done]
    for w in wards.itertuples():
        if w.ward_code in set(done["ward_code"]):
            continue
        found = {}
        for _ in range(SAMPLES):
            lat, lon = w.lat + rng.normal(0, 0.004), w.lon + rng.normal(0, 0.004)
            time.sleep(1.1)  # Nominatim policy: at most 1 request per second
            try:
                hit = session.get("https://nominatim.openstreetmap.org/reverse", timeout=20, params={
                    "lat": lat, "lon": lon, "format": "jsonv2", "zoom": 17, "accept-language": "vi"}).json()
            except Exception:
                continue
            road = (hit.get("address") or {}).get("road")
            if road and hit.get("category") == "highway":
                found[road] = (round(float(hit["lat"]), 6), round(float(hit["lon"]), 6))
        rows.append(pd.DataFrame([{"ward_code": w.ward_code, "street": s, "lat": c[0], "lon": c[1]} for s, c in found.items()]))
        pd.concat(rows).to_csv(OUT, index=False, encoding="utf-8")
        print(f"{w.ward}: {len(found)} streets", flush=True)


if __name__ == "__main__":
    main()
