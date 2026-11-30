# Train lại model giá thuê (trên local)

File `price_model.pkl` **phải nằm trong `hs-ai-service`** thì AI service mới dùng được. Một lệnh `make` tự làm cả chuỗi:

```
lấy tin từ DB local  →  train  →  vẽ biểu đồ  →  kiểm tra kết quả  →  copy .pkl sang hs-ai-service
```

```powershell
cd D:\Projects\homespace\hs-machine-learning
make train
```
Cần: `make` (đã có), `uv`, Docker, và container `hs-postgres` đang chạy (`docker start hs-postgres`). Xong thì **khởi động lại AI service** là dùng được model mới.

## Các lệnh
| Lệnh | Việc |
|---|---|
| `make train` | Làm cả chuỗi 4 bước |
| `make data` | Chỉ lấy dữ liệu ra `price/data/listings.csv` |
| `make model` | Chỉ train |
| `make charts` | Chỉ vẽ lại 7 biểu đồ |
| `make publish` | Chỉ copy model sang `hs-ai-service` (chỉ copy khi đạt điều kiện) |
| `make publish-force` | Copy dù chưa đạt điều kiện |
| `make test` | Chạy test của repo lab |

Đổi container hoặc tên DB: `make train CONTAINER=hs-postgres DB=homespace_core`.

## Chuỗi làm gì
1. **Lấy dữ liệu:** toàn bộ tin đã đăng trong DB (không cắt bớt) → `price/data/listings.csv`. Không có tin nào thì dừng.
2. **Train** và in kết quả.
3. **Vẽ lại 7 biểu đồ** trong `price/3_evaluation/figures/` (ghi đè file cũ) và notebook `evaluate.ipynb`.
4. **Copy model** sang `hs-ai-service`, chỉ khi **đạt cả hai**: máy học không tệ hơn cách tra bảng, và R² trên 0,8. Copy xong chạy test của AI service; hỏng thì tự trả model cũ về. Model cũ luôn được lưu ở `price/artifacts/backup/`.

Bước nào lỗi thì `make` **dừng ngay**, không chạy bước sau. Model của AI service chỉ bị đổi ở bước 4, và có bảo vệ ở trên. Script không bao giờ ghi vào DB (chỉ đọc).

## Đọc cảnh báo
Các thông báo của script bằng tiếng Anh. Khi copy model, nếu thấy dòng `WEAK GROUP: ROOM: off by 18% ...` nghĩa là một loại tin hoặc vùng có đủ mẫu mà sai số cao hơn 1,5 lần mức chung (thường do dữ liệu nhóm đó quá ít hoặc lẫn tin rác). Model vẫn được copy; hãy xem hình `07_error_by_group.png`.

## Sau này khi DB có dữ liệu thật
Vẫn **đúng một lệnh `make train`**, không đổi gì: model học từ các tin đang đăng trong DB. Dữ liệu thật cần **từ 1.500 tin** và **ít nhất 8 phường**. Nếu DB còn lẫn tin mô phỏng cũ thì xóa chúng trước, vì giá mô phỏng sẽ làm model học sai. Script chỉ lấy đặc điểm căn nhà, vị trí và giá, **không lấy** tên chủ nhà, email, số điện thoại hay mô tả tin.

Lấy dữ liệu từ DB Production (làm sau): chưa có trong lệnh này.

## Nạp lại 3.000 tin mô phỏng (nếu DB local bị xóa)
Chạy 3 file trong `price/data/prepared_sql/` (`listings_prepared_central.sql`, `_ring.sql`, `_outer.sql`) vào DB `homespace_core`; mỗi file lỗi thì không để lại gì, chạy lại không nhân đôi dữ liệu. Kiểm tra đủ bằng `price/1_prepare_data/check_prepared_data.sql`.

## Lỗi thường gặp
| Hiện tượng | Cách xử lý |
|---|---|
| `No such container` / `is not running` | `docker start hs-postgres` |
| `No listings in price/data/listings.csv` | DB chưa có tin đã đăng (xem mục nạp lại 3.000 tin) |
| `Need data from at least 8 wards ...` | Chờ thêm dữ liệu |
| `NOT PASSED` | Dữ liệu chưa đủ để máy học hơn cách tra bảng; chờ thêm hoặc `make publish-force` |
| `make: command not found` | Cài GNU Make (hoặc `scoop install make`) |
| API `/price/estimate` trả 503 | Xem log AI service; scikit-learn phải là bản 1.9.1 |

Biểu đồ để mở xem: `uv run jupyter lab price/3_evaluation/evaluate.ipynb`. Sai số trên dữ liệu mô phỏng **không phản ánh sai số ngoài đời**.
