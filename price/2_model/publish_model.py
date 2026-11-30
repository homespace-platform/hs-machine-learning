"""Copy the new price_model.pkl into hs-ai-service if it passes the minimum bar (`make publish` runs this after training).

Bar: machine learning is no worse than the lookup baseline, and R2 is above 0.8. If not, nothing is copied (unless --force).
After copying, the AI service tests run; if they fail, the old model is restored automatically.
"""
import argparse
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import joblib

ROOT = Path(__file__).resolve().parents[2]
AI = ROOT.parent / "hs-ai-service"
TARGET = AI / "src/homespace_ai/pricing/models/price_model.pkl"
NEW = ROOT / "price/artifacts/price_model.pkl"
BACKUP_DIR = ROOT / "price/artifacts/backup"


def problems(metrics: dict) -> list[str]:
    ml, base = metrics["test_ml"], metrics["test_baseline"]
    out = []
    if ml["MAPE_%"] > base["MAPE_%"]:
        out.append(f"ML is off by {ml['MAPE_%']}% but the lookup baseline only {base['MAPE_%']}%: not enough data for ML to win.")
    if ml["R2"] <= 0.8:
        out.append(f"R2 = {ml['R2']} (must be above 0.8).")
    return out


def weak_groups(metrics: dict) -> list[str]:
    """Groups (category, zone) with enough samples whose error is above 1.5x the overall error. Warning only, never blocks."""
    overall = metrics["test_ml"]["MAPE_%"]
    out = []
    for key in ("test_by_category", "test_by_zone"):
        for name, g in metrics.get(key, {}).items():
            if g["n"] >= 30 and g["MAPE_%"] > 1.5 * overall:
                out.append(f"{name}: off by {g['MAPE_%']}% (overall {overall}%, {g['n']} test listings)")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="copy even if the bar is not met")
    force = parser.parse_args().force

    new = joblib.load(NEW)  # written by train.py a moment ago
    metrics = new["metrics"]
    old = joblib.load(TARGET)["metrics"] if TARGET.exists() else None
    print(f"New model : off by {metrics['test_ml']['MAPE_%']}% (lookup {metrics['test_baseline']['MAPE_%']}%), R2 {metrics['test_ml']['R2']}")
    if old:
        print(f"Old model : off by {old['test_ml']['MAPE_%']}% (measured on its own data, not comparable if the data source changed)")

    for line in weak_groups(metrics):
        print("WEAK GROUP:", line)
    bad = problems(metrics)
    for line in bad:
        print("NOT PASSED:", line)
    if bad and not force:
        print("=> Not copying. Wait for more data, or run `make publish-force` if you accept it.")
        return 1

    backup = None
    if TARGET.exists():
        BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        backup = BACKUP_DIR / f"price_model.{datetime.now():%Y%m%d-%H%M%S}.pkl"
        shutil.copy2(TARGET, backup)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(NEW, TARGET)
    try:
        passed = subprocess.run(["uv", "run", "pytest", "tests/unit/test_price_estimate.py", "-q"], cwd=AI,
                                env={k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}).returncode == 0
    except OSError:  # if uv/pytest cannot even start, the old model must still be restored
        passed = False
    if not passed:
        if backup:
            shutil.copy2(backup, TARGET)
        print("=> AI service tests failed or could not run; old model restored.")
        return 1
    print(f"OK: copied to {TARGET}")
    if backup:
        print(f"Old model saved at {backup}")
    print("Next: restart the AI service. To ship to a server, commit the .pkl, push, then deploy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
