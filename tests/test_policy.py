from datetime import datetime, timedelta, timezone

import pytest

from sre_budget import SLO, Sample, Policy, compute_budget, decide, evaluate_rules
from sre_budget.models import Sample as S

NOW = datetime(2026, 1, 31, tzinfo=timezone.utc)
SLO999 = SLO(0.999)


def steady(bad_rate, minutes=60 * 24 * 3, step=5, per_step=3000):
    out = []
    for i in range(minutes // step):
        total = per_step
        bad = round(total * bad_rate)
        out.append(S(NOW - timedelta(minutes=step * i), total - bad, total))
    return sorted(out, key=lambda s: s.ts)


def test_rule_needs_both_windows():
    # long window burning (old errors) but short window clean -> must NOT fire
    samples = steady(0.0)
    samples = [S(s.ts, s.total - (s.total // 10 if s.ts < NOW - timedelta(minutes=30) else 0), s.total)
               for s in samples]
    fast = [r for r in evaluate_rules(samples, NOW, SLO999) if r.rule.name == "fast-burn"][0]
    assert fast.long_burn >= 14.4 and fast.short_burn == 0 and not fast.firing


def test_rule_fires_when_both_windows_burn():
    r = {x.rule.name: x for x in evaluate_rules(steady(0.02), NOW, SLO999)}
    assert r["fast-burn"].firing and r["drift"].firing


def test_rule_not_firing_without_data_in_short_window():
    samples = [S(NOW - timedelta(hours=2), 0, 100)]  # nothing in the last hour
    firing = {r.rule.name for r in evaluate_rules(samples, NOW, SLO999) if r.firing}
    assert not firing & {"fast-burn", "medium-burn"}  # short windows (5m, 30m) are empty


def budget(consumed):
    return compute_budget(1_000_000 - int(1000 * consumed), 1_000_000, SLO999)


def test_open_when_plenty_left():
    d = decide(budget(0.5), [])
    assert (d.state, d.deploy_allowed) == ("OPEN", True)


def test_caution_when_little_left_still_deploys():
    d = decide(budget(0.8), [])
    assert (d.state, d.deploy_allowed) == ("CAUTION", True)


def test_freeze_when_exhausted():
    d = decide(budget(1.0), [])
    assert (d.state, d.deploy_allowed) == ("FREEZE", False)


@pytest.mark.parametrize("ct", ["reliability", "security"])
def test_exempt_change_types_pass_freeze(ct):
    d = decide(budget(1.5), [], change_type=ct)
    assert d.state == "FREEZE" and d.deploy_allowed


def test_feature_blocked_in_freeze():
    assert not decide(budget(1.5), [], change_type="feature").deploy_allowed


def test_page_rule_freezes_even_with_budget_left():
    rules = evaluate_rules(steady(0.02), NOW, SLO999)
    assert decide(budget(0.1), rules).state == "FREEZE"
    assert decide(budget(0.1), rules, Policy(freeze_on_page=False)).state == "CAUTION"


def test_no_data_fails_closed():
    d = decide(compute_budget(0, 0, SLO999), [])
    assert d.state == "NO_DATA" and not d.deploy_allowed
