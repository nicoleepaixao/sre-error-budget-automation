PY ?= python3

.PHONY: install generate check test all
install:
	$(PY) -m pip install -e '.[dev]'
generate:
	PYTHONPATH=src $(PY) -m slo_burn generate slos generated
check:
	PYTHONPATH=src $(PY) -m slo_burn check slos generated
test:
	PYTHONPATH=src $(PY) -m pytest -q
all: check test
