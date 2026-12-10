# One command per stage. `make all` reproduces every number except device latency.
PY := eval/.venv/bin/python
MOBILE_SAM := https://github.com/ChaoningZhang/MobileSAM/archive/f706ad9c4eb7f219c00d9050e46328518ffb65d2.zip

.PHONY: all setup setup-smoke data prompts segmentation export latency quality smoke test demo

all: setup data prompts segmentation export quality latency

setup:
	npm ci
	uv venv -p 3.12 eval/.venv
	uv pip install -p eval/.venv -r eval/requirements.txt
	uv pip install -p eval/.venv --no-deps $(MOBILE_SAM)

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

latency:
	$(PY) eval/aggregate_latency.py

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
	node scripts/record-demo.mjs
