"""Đưa price_model.pkl mới sang hs-ai-service nếu đạt điều kiện tối thiểu (make publish gọi file này sau khi train).

Điều kiện: máy học không tệ hơn cách tra bảng, và R2 trên 0,8. Không đạt thì KHÔNG copy (trừ khi --force).
Sau khi copy chạy test của AI service; test hỏng thì tự trả model cũ về.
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
        out.append(f"Máy học lệch {ml['MAPE_%']}% nhưng cách tra bảng chỉ lệch {base['MAPE_%']}%: dữ liệu chưa đủ để máy học hơn.")
    if ml["R2"] <= 0.8:
        out.append(f"R2 = {ml['R2']} (cần trên 0,8).")
    return out


def weak_groups(metrics: dict) -> list[str]:
    """Nhóm (loại tin, vùng) có đủ mẫu mà sai số cao hơn 1,5 lần mức chung. Chỉ cảnh báo, không chặn."""
    overall = metrics["test_ml"]["MAPE_%"]
    out = []
    for key in ("test_by_category", "test_by_zone"):
        for name, g in metrics.get(key, {}).items():
            if g["n"] >= 30 and g["MAPE_%"] > 1.5 * overall:
                out.append(f"{name}: lệch {g['MAPE_%']}% (chung {overall}%, {g['n']} tin thử)")
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="copy dù chưa đạt điều kiện")
    force = parser.parse_args().force

    new = joblib.load(NEW)  # file do chính train.py vừa tạo
    metrics = new["metrics"]
    old = joblib.load(TARGET)["metrics"] if TARGET.exists() else None
    print(f"Model mới : lệch {metrics['test_ml']['MAPE_%']}% (tra bảng {metrics['test_baseline']['MAPE_%']}%), R2 {metrics['test_ml']['R2']}")
    if old:
        print(f"Model cũ  : lệch {old['test_ml']['MAPE_%']}% (đo trên dữ liệu lúc đó, không so thẳng được nếu đổi nguồn dữ liệu)")

    for line in weak_groups(metrics):
        print("LƯU Ý nhóm yếu:", line)
    bad = problems(metrics)
    for line in bad:
        print("CHƯA ĐẠT:", line)
    if bad and not force:
        print("=> Không copy. Chờ thêm dữ liệu, hoặc chạy lại với -Force nếu bạn chấp nhận.")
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
    except OSError:  # không chạy được uv/pytest cũng phải trả model cũ về
        passed = False
    if not passed:
        if backup:
            shutil.copy2(backup, TARGET)
        print("=> Test của AI service hỏng hoặc không chạy được, đã trả model cũ về.")
        return 1
    print(f"OK: đã copy sang {TARGET}")
    if backup:
        print(f"Model cũ được lưu ở {backup}")
    print("Việc tiếp theo: khởi động lại AI service. Muốn lên server thì commit file .pkl, push, rồi Deploy trên Dokploy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
