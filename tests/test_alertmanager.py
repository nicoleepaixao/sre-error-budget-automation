"""Alertmanager config: structure and a small first-match routing simulation (amtool not required)."""
import re

import yaml

from slo_burn.generator import TIERS
from conftest import ROOT

CFG = yaml.safe_load((ROOT / "manifests" / "alertmanager" / "config.yaml").read_text())


def _match(matcher: str, labels: dict) -> bool:
    k, op, v = re.match(r'^(\w+)(=~|=)"(.*)"$', matcher).groups()
    val = labels.get(k, "")
    return re.fullmatch(v, val) is not None if op == "=~" else val == v


def route(labels: dict) -> str:
    for r in CFG["route"]["routes"]:
        if all(_match(m, labels) for m in r["matchers"]):
            return r["receiver"]
    return CFG["route"]["receiver"]


def test_every_route_receiver_exists():
    names = {r["name"] for r in CFG["receivers"]}
    assert CFG["route"]["receiver"] in names
    assert {r["receiver"] for r in CFG["route"]["routes"]} <= names


def test_tiers_route_to_expected_receivers():
    for t in TIERS:
        got = route({"route": t.route, "severity": t.severity, "burn_tier": t.tier})
        assert got == ("pagerduty-oncall" if t.route == "page" else "slack-slo-tickets"), t.tier


def test_unlabelled_alert_goes_to_null_receiver():
    assert route({"severity": "critical"}) == "default-null"


def test_inhibition_silences_slower_tiers_per_slo():
    rule = CFG["inhibit_rules"][0]
    assert rule["equal"] == ["slo_service", "slo_name"]
    assert 'burn_tier="fast"' in rule["source_matchers"]


def test_no_inline_secrets():
    text = (ROOT / "manifests" / "alertmanager" / "config.yaml").read_text()
    assert "hooks.slack.com" not in text and "routing_key:" not in text and "api_url:" not in text
