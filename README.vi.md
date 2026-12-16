<div align="center">

# HomeSpace Machine Learning Lab

**Nơi xây dựng, đánh giá mô hình của HomeSpace rồi bàn giao cho AI service.**

**Tiếng Việt** · [English](README.md)

![Python 3.12](https://img.shields.io/badge/Python%203.12-2563eb?style=flat-square) ![scikit-learn](https://img.shields.io/badge/scikit--learn-2563eb?style=flat-square) ![pandas](https://img.shields.io/badge/pandas-2563eb?style=flat-square) ![Jupyter](https://img.shields.io/badge/Jupyter-2563eb?style=flat-square) ![Last commit](https://img.shields.io/github/last-commit/homespace-platform/hs-machine-learning?style=flat-square&label=last%20commit) ![Commits](https://img.shields.io/github/commit-activity/t/homespace-platform/hs-machine-learning?style=flat-square&label=commits)

</div>

---

## Tổng quan

Phòng thí nghiệm tách khỏi codebase chính. Hiện chứa mô hình gợi ý giá thuê: random forest dự đoán giá/m² từ loại nhà, tọa độ, diện tích và nội thất, so sánh với baseline giá trung vị. `hs-ai-service` dùng mô hình bốn tiêu chí và chỉ trả giá khi đủ dữ liệu. Repo cũng sinh bộ dữ liệu seed 3.000 tin đăng.

[Cách đọc 9 biểu đồ và sơ đồ quy trình và 4 tiêu chí định giá](docs/README.md)

## Tính năng chính

- **Chuẩn bị dữ liệu** — dải giá thị trường, phường/xã, tên đường thật (OpenStreetMap) và bộ sinh tin đăng.
- **Pipeline huấn luyện** — feature engineering, huấn luyện và đánh giá kèm biểu đồ.
- **Xuất bản có ngưỡng** — chỉ chép mô hình sang `hs-ai-service` khi đạt ngưỡng.
- **Seed SQL** — 3 file SQL kèm ảnh lưu trên S3.

## Vai trò trong hệ thống

| | |
|---|---|
| **Cổng / điểm truy cập** | `n/a` |
| **Phụ thuộc** | Core PostgreSQL (export), Docker |
| **Được dùng bởi** | hs-ai-service consumes `price_model.pkl` |
| **Triển khai** | Run manually; no service |

### Kiến trúc

```mermaid
flowchart LR
    web["Web<br/>Next.js"] & mobile["Mobile<br/>Expo"] & admin["Admin<br/>React + Vite"] --> gw["API Gateway<br/>:8080"]
    gw --> core["Core API<br/>:8081"] & ai["AI Service<br/>:8084"] & chat["Chat<br/>:8082"] & news["News<br/>:8083"] & notif["Notification<br/>:8085"]
    gw -. discovery .-> eureka["Discovery<br/>:8761"]
    kc["Keycloak"] -. JWT .-> gw
    core --> pg[("PostgreSQL")] & redis[("Redis")]
    core --> chain["Smart contracts<br/>Sepolia"]
    ai --> pgv[("pgvector")] & mongo[("MongoDB")]
    ai -. price model .- ml["Machine learning lab"]
    chat & news & notif --> mongo
    core & chat & news & kc --> kafka{{"Kafka"}} --> notif
    classDef cur fill:#2563eb,stroke:#1e3a8a,color:#fff,stroke-width:3px
    class ml cur
```

## Công nghệ

| Hạng mục | Công nghệ |
|---|---|
| Language | Python ≥ 3.12 |
| Libraries | scikit-learn, pandas, joblib, matplotlib |
| Tooling | uv, JupyterLab, pytest, Make |

## Bắt đầu

**Yêu cầu:** Python ≥ 3.12, uv. Docker chỉ cần cho bước xuất dữ liệu Core.

**Chạy local**

```bash
uv sync
make model charts
```

**Kiểm thử và build**

```bash
make test
```

## Cấu hình

Dùng `make model charts` để chạy với CSV hiện có. `make train` còn xuất dữ liệu từ Core và gọi bước chuyển mô hình sang AI Service. Giữ đúng thứ tự 7 cột khi cập nhật mô hình. Kết quả mô phỏng chưa đo độ chính xác trên thị trường thực.

## Cấu trúc thư mục

| Đường dẫn | Mô tả |
|---|---|
| `price/0_market/` | Phường/xã, tên đường và dải giá |
| `price/1_prepare_data/` | Sinh dữ liệu và tạo seed SQL |
| `price/2_model/` | Feature, huấn luyện và xuất bản |
| `price/3_evaluation/` | Notebook và biểu đồ đánh giá |
| `price/data/` | Tin đăng, SQL và ảnh |

## Tài liệu

- [Hướng dẫn huấn luyện](docs/HUONG_DAN_TRAIN.md)
- [Danh sách ảnh seed](price/data/images/README.md)

## Repo liên quan

[`hs-ai-service`](https://github.com/homespace-platform/hs-ai-service) · [`hs-core-api`](https://github.com/homespace-platform/hs-core-api)

---

<div align="center">

Thuộc **[Nền tảng HomeSpace](https://github.com/homespace-platform)**

</div>
