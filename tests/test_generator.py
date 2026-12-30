import re

import pytest
import yaml

from slo_burn.cli import main, render_all
from slo_burn.generator import TIERS, WINDOWS, prometheus_rule
from slo_burn.model import load_service_level

from conftest import ROOT, SLO_FILES


def test_there_are_example_slos():
    assert len(SLO_FILES) >= 3


@pytest.mark.parametrize("path", SLO_FILES, ids=lambda p: p.stem)
def test_structure_of_generated_rule(path):
    sl = load_service_level(path)
    doc = prometheus_rule(sl)
    assert doc["apiVersion"] == "monitoring.coreos.com/v1" and doc["kind"] == "PrometheusRule"
    names = [g["name"] for g in doc["spec"]["groups"]]
    assert len(names) == len(set(names)), "group names must be unique"
    assert len(names) == 3 * len(sl.slos)
    for slo in sl.slos:
        rules = [r for g in doc["spec"]["groups"] for r in g["rules"]
                 if r["labels"]["slo_name"] == slo.name]
        records = [r["record"] for r in rules if "record" in r]
        alerts = [r for r in rules if "alert" in r]
        # one SLI recording per window, 4 alert tiers
        for w in WINDOWS:
            assert f"slo:sli_error:ratio_rate{w}" in records
        assert [a["labels"]["burn_tier"] for a in alerts] == [t.tier for t in TIERS]
        for a in alerts:
            assert a["alert"] == slo.alert_name
            assert a["labels"]["route"] in {"page", "ticket"}
            assert a["annotations"]["runbook_url"].startswith("https://")
            # every alert needs BOTH windows (multi-window) and balanced parentheses
            assert a["expr"].count(" and ") == 1
            assert a["expr"].count("(") == a["expr"].count(")")
            assert a["expr"].count("{") == a["expr"].count("}")


def test_alert_expr_uses_factor_times_budget(api_gateway_groups):
    exprs = {r["labels"]["burn_tier"]: r["expr"] for g in api_gateway_groups for r in g["rules"]
             if r.get("alert") and r["labels"]["slo_name"] == "availability"}
    assert "ratio_rate1h" in exprs["fast"] and "ratio_rate5m" in exprs["fast"]
    assert exprs["fast"].count("(14.4 * 0.001)") == 2
    assert "ratio_rate3d" in exprs["chronic"] and "ratio_rate6h" in exprs["chronic"]
    assert exprs["chronic"].count("(1 * 0.001)") == 2


def test_budget_for_four_nines_has_no_float_noise():
    sl = load_service_level(ROOT / "slos" / "payment-service.yaml")
    doc = prometheus_rule(sl)
    text = yaml.safe_dump(doc)
    assert "(14.4 * 0.0001)" in text
    assert "0.00009999" not in text and "0.0001000000" not in text


def test_latency_error_query_is_total_minus_good_bucket():
    sl = load_service_level(ROOT / "slos" / "api-gateway.yaml")
    lat = next(s for s in sl.slos if s.name == "latency")
    assert "_count" in lat.error_query and "_bucket" in lat.error_query and " - " in lat.error_query
    assert 'le="0.3"' in lat.error_query


def test_every_alert_references_recorded_series():
    for path in SLO_FILES:
        doc = prometheus_rule(load_service_level(path))
        recorded = {r["record"] for g in doc["spec"]["groups"] for r in g["rules"] if "record" in r}
        for g in doc["spec"]["groups"]:
            for r in g["rules"]:
                if "alert" in r:
                    used = set(re.findall(r"(slo:[a-z_:0-9]+?)\{", r["expr"]))
                    assert used and used <= recorded, (path.name, used - recorded)


def test_committed_generated_files_are_up_to_date():
    rendered = render_all(ROOT / "slos")
    gen = ROOT / "generated"
    assert {p.name for p in gen.glob("*.yaml")} == set(rendered)
    for name, text in rendered.items():
        assert (gen / name).read_text(encoding="utf-8") == text, f"{name} is stale: run make generate"


def test_generated_files_are_valid_yaml_and_deterministic():
    a, b = render_all(ROOT / "slos"), render_all(ROOT / "slos")
    assert a == b
    for text in a.values():
        assert yaml.safe_load(text)["kind"] == "PrometheusRule"


def test_cli_generate_then_check(tmp_path):
    out = tmp_path / "out"
    assert main(["generate", str(ROOT / "slos"), str(out)]) == 0
    assert main(["check", str(ROOT / "slos"), str(out)]) == 0
    f = next(out.glob("*.yaml"))
    f.write_text(f.read_text() + "# drift\n")
    assert main(["check", str(ROOT / "slos"), str(out)]) == 1
    (out / "orphan.yaml").write_text("x: 1\n")
    assert main(["check", str(ROOT / "slos"), str(out)]) == 1


def test_cli_rejects_invalid_slo(tmp_path):
    d = tmp_path / "slos"
    d.mkdir()
    (d / "bad.yaml").write_text("apiVersion: sloth.slok.dev/v1\nkind: Nope\n")
    assert main(["generate", str(d), str(tmp_path / "o")]) == 2


def test_plain_format_has_only_groups(tmp_path):
    assert main(["generate", str(ROOT / "slos"), str(tmp_path), "--format", "plain"]) == 0
    doc = yaml.safe_load(next(tmp_path.glob("*.yaml")).read_text())
    assert list(doc) == ["groups"]
