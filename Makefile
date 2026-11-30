# Train lai model gia thue tu DB local (Docker) roi copy price_model.pkl sang hs-ai-service.
#
#   make train           lay du lieu -> train -> ve bieu do -> copy model sang hs-ai-service
#   make data            chi lay du lieu ra price/data/listings.csv
#   make model           chi train
#   make charts          chi ve lai bieu do
#   make publish         chi copy model sang hs-ai-service (chi copy khi dat dieu kien)
#   make publish-force   copy du chua dat dieu kien
#   make test            chay test cua repo lab
#
# Doi container hoac ten DB:  make train CONTAINER=hs-postgres DB=homespace_core
# Lenh dung chung cho cmd.exe va sh, nen khong dung dau ; && || hay chuyen huong o day.

CONTAINER ?= hs-postgres
DB ?= homespace_core
export PYTHONIOENCODING = utf-8

.PHONY: help train data model charts publish publish-force test

help:
	@echo make train / data / model / charts / publish / publish-force / test
	@echo Chi tiet: docs/HUONG_DAN_TRAIN.md

train: data model charts publish

data:
	@echo == 1/4 Lay du lieu tu DB local ==
	docker cp price/1_prepare_data/export_listings.psql $(CONTAINER):/q.psql
	docker cp price/1_prepare_data/export_listings.sh $(CONTAINER):/export.sh
	docker exec $(CONTAINER) sh /export.sh $(DB)
	docker cp $(CONTAINER):/tmp/listings.csv price/data/listings.csv

model:
	@echo == 2/4 Train ==
	uv run python price/2_model/train.py

charts:
	@echo == 3/4 Ve lai bieu do ==
	uv run jupyter nbconvert --to notebook --execute --inplace price/3_evaluation/evaluate.ipynb

publish:
	@echo == 4/4 Copy model sang hs-ai-service ==
	uv run python price/2_model/publish_model.py

publish-force:
	uv run python price/2_model/publish_model.py --force

test:
	uv run pytest -q
