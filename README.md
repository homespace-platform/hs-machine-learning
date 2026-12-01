# hs-machine-learning

Machine learning lab for HomeSpace, kept apart from the main codebase. Models are built and evaluated here; a model that passes the bar is handed to `hs-ai-service`.

## Rental price suggestion (`price/`)

Suggests a monthly rent for a room, apartment or house from its area, location, furnishing and features. The model is a random forest trained on listings exported from the Core database; it predicts price per m2 and is compared with a median-price lookup.

| Folder | Content |
|---|---|
| `0_market/` | Ward list with coordinates, real street names, and the zone price levels used to simulate data |
| `1_prepare_data/` | Data generation, SQL builder for the prepared listings, and the export query for Core |
| `2_model/` | Feature engineering, training, and publishing the model to `hs-ai-service` |
| `3_evaluation/` | Evaluation notebook and charts |

The operating guide is in Vietnamese: [docs/HUONG_DAN_TRAIN.md](docs/HUONG_DAN_TRAIN.md).

## Data and licence notes

- Training data is simulated until real listings exist. Error figures on simulated data show that the pipeline works; they do not measure accuracy on the real market.
- Street names and reference coordinates come from OpenStreetMap, (c) OpenStreetMap contributors, ODbL.
- The listing SQL template lives in `price/1_prepare_data/template/`; the 3 generated seed files are in `price/data/prepared_sql/`.
