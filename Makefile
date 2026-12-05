PYTHON ?= python3
IMAGE ?= auditra
CALLS ?= 10000

.PHONY: run test benchmark
run:
	mkdir -p reports
	docker build -t $(IMAGE) .
	docker run --rm -v "$(PWD)/reports:/app/reports" $(IMAGE)

test:
	PYTHONPATH=src $(PYTHON) -m unittest discover -s tests -v

benchmark:
	PYTHONPATH=src $(PYTHON) -m auditra.benchmark --calls $(CALLS)
