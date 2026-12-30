"""Scenario tests: evaluate the alert expressions from the generated rules on synthetic traffic.

Time unit: 1 sample = 1 minute. SLO under test: api-gateway availability, 99.9% (budget 0.001).
"""
import pytest

from slo_burn.simulate import concat, constant, evaluate, first_true, parse_alerts, window_ratio

DAY = 1440
BUDGET = 0.001


@pytest.fixture(scope="module")
def alerts(api_gateway_groups):
    return parse_alerts(api_gateway_groups, "availability")


def fired(states):
    return {tier for tier, s in states.items() if any(s)}


def test_parse_recovers_thresholds(alerts):
    assert {a.tier: round(a.threshold, 10) for a in alerts} == {
        "fast": 0.0144, "moderate": 0.006, "slow": 0.003, "chronic": 0.001}


def test_window_ratio_basics():
    r = window_ratio([0, 0, 10, 0], [100, 100, 100, 100], "5m")
    assert r == pytest.approx([0, 0, 10 / 300, 10 / 400])
    assert window_ratio([0], [0], "5m") == [0.0]  # no traffic -> no ratio, no alert


def test_01_normal_operation_no_alerts(alerts):
    # 7 days at 0.05% errors: half of the budget rate (0.5x)
    e, t = constant(7 * DAY, 0.0005)
    assert fired(evaluate(alerts, e, t)) == set()


def test_02_acute_incident_pages_within_two_minutes_and_resets_fast(alerts):
    # 1 day healthy, 60 min at 30% errors (300x burn), then healthy again
    start, length = DAY, 60
    e, t = concat(constant(start, 0.0001), constant(length, 0.30), constant(DAY, 0.0001))
    st = evaluate(alerts, e, t)
    assert {"fast", "moderate", "slow"} <= fired(st)
    assert first_true(st["fast"]) - start <= 2, "page should fire within 2 minutes of onset"

    end = start + length
    resolved = first_true([not s for s in st["fast"]], start=end)
    assert resolved - end <= 6, "short window must reset the page ~5 min after errors stop"
    # the point of multi-window: the long window is STILL above threshold when the alert resets
    long_1h = window_ratio(e, t, "1h")
    assert long_1h[resolved] > 0.0144


def test_03_one_minute_blip_does_not_page(alerts):
    # a single minute at 50% errors burns ~1.2% of the 30d budget: not worth waking anyone up
    e, t = concat(constant(DAY, 0.0001), constant(1, 0.5), constant(2 * 60, 0.0001))
    assert fired(evaluate(alerts, e, t)) == set()


def test_04_chronic_degradation_only_opens_a_ticket(alerts):
    # 3 days healthy baseline, then 10 days at 0.15% errors (1.5x burn)
    base = 3 * DAY
    e, t = concat(constant(base, 0.0001), constant(10 * DAY, 0.0015))
    st = evaluate(alerts, e, t)
    assert fired(st) == {"chronic"}
    days_to_fire = (first_true(st["chronic"]) - base) / DAY
    # the 3d window needs ~1.9 days of bad traffic to average above 0.1%
    assert 1.8 < days_to_fire < 2.1


def test_05_slow_burn_4x_is_a_ticket_not_a_page(alerts):
    # 0.4% errors (4x) for 2 days after a healthy week: ticket tiers, no page
    e, t = concat(constant(7 * DAY, 0.0001), constant(2 * DAY, 0.004))
    st = evaluate(alerts, e, t)
    assert fired(st) == {"slow", "chronic"}


def test_06_moderate_burn_8x_pages_as_warning(alerts):
    # 0.8% errors (8x) for 8 hours: between the 6x and 14.4x thresholds
    e, t = concat(constant(DAY, 0.0001), constant(8 * 60, 0.008))
    st = evaluate(alerts, e, t)
    assert "moderate" in fired(st) and "fast" not in fired(st)


def test_07_traffic_weighted_ratio_not_average_of_ratios(alerts):
    # 59 min of low traffic with 100% errors vs 1 min of heavy healthy traffic: ratio is weighted
    e = [10.0] * 59 + [0.0]
    t = [10.0] * 59 + [100000.0]
    assert window_ratio(e, t, "1h")[-1] == pytest.approx(590 / (590 + 100000))
