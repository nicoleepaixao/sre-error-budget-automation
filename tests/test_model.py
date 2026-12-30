import copy

import pytest

from slo_burn.model import SLOError, parse_service_level

BASE = {
    "apiVersion": "sloth.slok.dev/v1",
    "kind": "PrometheusServiceLevel",
    "metadata": {"name": "x", "namespace": "monitoring"},
    "spec": {
        "service": "svc",
        "slos": [{
            "name": "availability",
            "objective": 99.9,
            "sli": {"events": {"errorQuery": "sum(rate(e[{{.window}}]))",
                               "totalQuery": "sum(rate(t[{{.window}}]))"}},
            "alerting": {"name": "SvcAvailability"},
        }],
    },
}


def mutated(fn):
    d = copy.deepcopy(BASE)
    fn(d)
    return d


def test_valid_document():
    sl = parse_service_level(BASE)
    assert sl.service == "svc" and sl.namespace == "monitoring"
    assert sl.slos[0].error_budget == pytest.approx(0.001)


@pytest.mark.parametrize("obj", [0, 100, -1, 101, "99.9", True])
def test_invalid_objective(obj):
    with pytest.raises(SLOError, match="objective"):
        parse_service_level(mutated(lambda d: d["spec"]["slos"][0].__setitem__("objective", obj)))


def test_query_needs_window_placeholder():
    def f(d):
        d["spec"]["slos"][0]["sli"]["events"]["errorQuery"] = "sum(rate(e[5m]))"
    with pytest.raises(SLOError, match="window"):
        parse_service_level(mutated(f))


def test_reserved_label_rejected():
    def f(d):
        d["spec"]["slos"][0]["alerting"]["labels"] = {"severity": "critical"}
    with pytest.raises(SLOError, match="reserved"):
        parse_service_level(mutated(f))


def test_duplicate_slo_name_rejected():
    def f(d):
        d["spec"]["slos"].append(copy.deepcopy(d["spec"]["slos"][0]))
    with pytest.raises(SLOError, match="duplicate"):
        parse_service_level(mutated(f))


def test_wrong_kind_rejected():
    with pytest.raises(SLOError, match="kind"):
        parse_service_level(mutated(lambda d: d.__setitem__("kind", "Other")))


def test_bad_service_name_rejected():
    with pytest.raises(SLOError, match="service"):
        parse_service_level(mutated(lambda d: d["spec"].__setitem__("service", "Bad_Name")))
