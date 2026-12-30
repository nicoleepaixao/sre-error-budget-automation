"""The burn rate table must match the Google SRE Workbook (30-day period)."""
import pytest

from slo_burn.generator import TIERS, WINDOWS, window_minutes


def test_budget_consumed_per_tier():
    # factor x long_window / 30d
    expected = {"fast": 0.02, "moderate": 0.05, "slow": 0.10, "chronic": 0.10}
    for t in TIERS:
        assert t.budget_consumed == pytest.approx(expected[t.tier]), t.tier


def test_short_window_is_one_twelfth_of_long():
    for t in TIERS:
        assert window_minutes(t.short_window) * 12 == window_minutes(t.long_window), t.tier


def test_routes_and_severities():
    by = {t.tier: t for t in TIERS}
    assert (by["fast"].route, by["fast"].severity) == ("page", "critical")
    assert (by["moderate"].route, by["moderate"].severity) == ("page", "warning")
    assert by["slow"].route == by["chronic"].route == "ticket"


def test_windows_sorted_and_unique():
    mins = [window_minutes(w) for w in WINDOWS]
    assert mins == sorted(set(mins))
    assert WINDOWS == ("5m", "30m", "1h", "2h", "6h", "1d", "3d")


def test_window_minutes_rejects_unknown_unit():
    with pytest.raises(ValueError):
        window_minutes("2w")
