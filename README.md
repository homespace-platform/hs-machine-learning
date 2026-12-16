<div align="center">

# HomeSpace Machine Learning Lab

**Where HomeSpace models are built, evaluated and handed to the AI service.**

**English** · [Tiếng Việt](README.vi.md)

![Python 3.12](https://img.shields.io/badge/Python%203.12-2563eb?style=flat-square) ![scikit-learn](https://img.shields.io/badge/scikit--learn-2563eb?style=flat-square) ![pandas](https://img.shields.io/badge/pandas-2563eb?style=flat-square) ![Jupyter](https://img.shields.io/badge/Jupyter-2563eb?style=flat-square) ![Last commit](https://img.shields.io/github/last-commit/homespace-platform/hs-machine-learning?style=flat-square&label=last%20commit) ![Commits](https://img.shields.io/github/commit-activity/t/homespace-platform/hs-machine-learning?style=flat-square&label=commits)

</div>

---

## Overview

A lab kept apart from the main codebase. It currently hosts the rental price suggestion model: a random forest that predicts price per m² from category, coordinates, area, and furnishing, compared with a median-price baseline. `hs-ai-service` uses the four-input model and checks coverage before prediction. The repository also generates the 3,000-listing seed data set.

[Four inputs, nine charts and a training flowchart (Vietnamese)](docs/README.md)

## Key features

- **Data preparation** — market price bands, wards, real street names (OpenStreetMap) and a listing generator.
- **Training pipeline** — feature engineering, training and evaluation with charts.
- **Quality gate publishing** — copies the model into `hs-ai-service` only if it passes the bar.
- **Seed SQL** — 3 prepared SQL files with images hosted on S3.

## Role in the platform

| | |
|---|---|
| **Port / endpoint** | `n/a` |
| **Depends on** | Core PostgreSQL (export), Docker |
| **Used by** | hs-ai-service consumes `price_model.pkl` |
| **Deployment** | Run manually; no service |

### Architecture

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

## Tech stack

| Layer | Technology |
|---|---|
| Language | Python ≥ 3.12 |
| Libraries | scikit-learn, pandas, joblib, matplotlib |
| Tooling | uv, JupyterLab, pytest, Make |

## Getting started

**Prerequisites:** Python ≥ 3.12, uv. Docker is only needed for a Core database export.

**Run locally**

```bash
uv sync
make model charts
```

**Test and build**

```bash
make test
```

## Configuration

Use `make model charts` with the existing CSV. `make train` also exports from Core and invokes publishing. Keep the seven encoded columns in sync with the AI service. Simulated results do not establish real-market accuracy.

## Project structure

| Path | Description |
|---|---|
| `price/0_market/` | Wards, streets and price bands |
| `price/1_prepare_data/` | Data generation and seed SQL builder |
| `price/2_model/` | Features, training and publishing |
| `price/3_evaluation/` | Evaluation notebook and charts |
| `price/data/` | Listings, prepared SQL and images |

## Documentation

- [Training guide (Vietnamese)](docs/HUONG_DAN_TRAIN.md)
- [Seed image list](price/data/images/README.md)

## Related repositories

[`hs-ai-service`](https://github.com/homespace-platform/hs-ai-service) · [`hs-core-api`](https://github.com/homespace-platform/hs-core-api)

---

<div align="center">

Part of **[HomeSpace Platform](https://github.com/homespace-platform)**

</div>
