PY ?= python3

.PHONY: install generate check test all
install:
	$(PY) -m pip install -e '.[dev]'
generate:
	PYTHONPATH=src $(PY) -m slo_burn generate slos generated
promtool-test:
	PYTHONPATH=src $(PY) -m slo_burn generate slos /tmp/slo-plain --format plain
	cp tests/promtool/api-gateway.test.yaml /tmp/slo-plain/
	promtool test rules /tmp/slo-plain/api-gateway.test.yaml
check:
	PYTHONPATH=src $(PY) -m slo_burn check slos generated
test:
	PYTHONPATH=src $(PY) -m pytest -q
all: check test
