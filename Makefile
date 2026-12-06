PYTHON ?= python3
IMAGE ?= auditra
CALLS ?= 100000

.PHONY: run test benchmark evaluate serve
run:
	mkdir -p reports
	docker build -t $(IMAGE) .
	docker run --rm -v "$(CURDIR)/reports:/app/reports" $(IMAGE)

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

benchmark:
	PYTHONPATH=src $(PYTHON) -m auditra.benchmark --calls $(CALLS)

serve:
	PYTHONPATH=src $(PYTHON) -m auditra.api --host 127.0.0.1 --port 8080

evaluate:
	PYTHONPATH=src $(PYTHON) -m auditra.evaluation --input examples/evaluation_dataset.json --output reports/evaluation.json
