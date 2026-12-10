# One command per stage. `make all` reproduces every number except device latency.
PY := eval/.venv/bin/python
MOBILE_SAM := https://github.com/ChaoningZhang/MobileSAM/archive/f706ad9c4eb7f219c00d9050e46328518ffb65d2.zip

.PHONY: all setup setup-smoke data prompts segmentation export latency quality readme smoke test demo

all: setup data prompts segmentation export quality latency readme

setup:
	npm ci
	uv venv -p 3.12 eval/.venv
	uv pip install -p eval/.venv -r eval/requirements.txt
	uv pip install -p eval/.venv --no-deps $(MOBILE_SAM)

# What CI installs: enough for the tests and the 5-image smoke run, without PyTorch.
setup-smoke:
	npm ci
	uv venv -p 3.12 eval/.venv
	uv pip install -p eval/.venv -r eval/requirements-smoke.txt

data:
	$(PY) eval/fetch.py annotations
	$(PY) eval/sample.py
	$(PY) eval/fetch.py images eval train
	$(PY) eval/fetch.py models

prompts:
	$(PY) eval/prompts.py eval train smoke
	node eval/to_sam_prompts.mjs eval train smoke

segmentation:
	$(PY) eval/run_models.py onnx eval
	$(PY) eval/run_models.py mobile eval
	$(PY) eval/run_models.py vitb eval
	$(PY) eval/report.py
	$(PY) eval/failures.py

export:
	$(PY) eval/dump_masks.py
	node eval/export_fidelity.mjs

quality:
	$(PY) eval/run_models.py onnx train
	$(PY) eval/quality/train.py
	$(PY) eval/quality/make_fixtures.py

latency:
	$(PY) eval/aggregate_latency.py

readme:
	python3 eval/readme_tables.py

smoke:
	$(PY) eval/fetch.py images smoke
	$(PY) eval/fetch.py models onnx
	$(PY) eval/prompts.py smoke
	node eval/to_sam_prompts.mjs smoke
	$(PY) eval/run_models.py onnx smoke
	$(PY) eval/smoke.py

test:
	npm run check
	cd eval && .venv/bin/python -m pytest -q

demo:
	npm run build
	node scripts/record-demo.mjs
