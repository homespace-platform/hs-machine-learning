# Retrain the rental price model from the local (Docker) DB, then copy price_model.pkl into hs-ai-service.
#
#   make train           get data -> train -> redraw charts -> copy the model into hs-ai-service
#   make data            only export listings to price/data/listings.csv
#   make model           only train
#   make charts          only redraw the charts
#   make publish         only copy the model into hs-ai-service (copies only if it passes the bar)
#   make publish-force   copy even if it does not pass the bar
#   make test            run the lab tests
#
# Change the container or DB name:  make train CONTAINER=hs-postgres DB=homespace_core
# Commands are kept portable between cmd.exe and sh, so no ; && || or redirects here.

CONTAINER ?= hs-postgres
DB ?= homespace_core
export PYTHONIOENCODING = utf-8

.PHONY: help train data model charts publish publish-force test

help:
	@echo make train / data / model / charts / publish / publish-force / test
	@echo Guide: docs/HUONG_DAN_TRAIN.md

train: data model charts publish

data:
	@echo == 1/4 Export listings from the local DB ==
	docker cp price/1_prepare_data/export_listings.psql $(CONTAINER):/q.psql
	docker cp price/1_prepare_data/export_listings.sh $(CONTAINER):/export.sh
	docker exec $(CONTAINER) sh /export.sh $(DB)
	docker cp $(CONTAINER):/tmp/listings.csv price/data/listings.csv

model:
	@echo == 2/4 Train ==
	uv run python price/2_model/train.py

charts:
	@echo == 3/4 Redraw charts ==
	uv run jupyter nbconvert --to notebook --execute --inplace price/3_evaluation/evaluate.ipynb

publish:
	@echo == 4/4 Copy the model into hs-ai-service ==
	uv run python price/2_model/publish_model.py

publish-force:
	uv run python price/2_model/publish_model.py --force

test:
	uv run pytest -q
