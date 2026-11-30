# hs-machine-learning-lab

Lab ML tách khỏi codebase chính của HomeSpace. Thử nghiệm ở đây, đạt yêu cầu mới đưa model sang `hs-ai-service`.

## Cài đặt
```bash
uv sync
uv run jupyter lab      # mở notebook
uv run pytest           # chạy test
```

## Bài toán: Tham khảo giá thuê (`price/`)
| Bước | Thư mục | Kết quả |
|---|---|---|
| 0 | `0_market/` | Khung giá theo vùng/phường × loại tin (có nguồn) |
| 1 | `1_prepare_data/` | Sinh dữ liệu seed 3 vùng (trung tâm / vành đai / ngoại thành) → `data/` |
| 2 | `2_model/` | Train → `artifacts/price_model.pkl` |
| 3 | `3_evaluation/` | MAE, so với baseline trung vị, biểu đồ |

### Train lại (1 lệnh)
```powershell
make train      # học từ các tin đang đăng trong DB local (hiện 3.000 tin; sau này là dữ liệu thật)
```
Tự làm: lấy dữ liệu → train → vẽ biểu đồ → kiểm tra → copy `price_model.pkl` sang `hs-ai-service`. Chi tiết: [docs/HUONG_DAN_TRAIN.md](docs/HUONG_DAN_TRAIN.md).

Ghi chú:
- Python 3.12 giống `hs-ai-service`. Phiên bản `scikit-learn` phải **trùng** giữa lab và service, nếu khác thì file `.pkl` có thể không mở được.
- `data/` và `artifacts/` không commit, vì sinh lại được.
- Dữ liệu tham khảo trong `hs-infra/postgres` **chỉ đọc**, không sửa.
- Tọa độ lấy từ © OpenStreetMap contributors (ODbL).
