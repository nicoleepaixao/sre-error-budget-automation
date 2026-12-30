import pytest

from sre_budget import SLO, burn_rate, compute_budget


def test_slo_budget_fraction():
    assert SLO(0.999).budget_fraction == pytest.approx(0.001)


@pytest.mark.parametrize("target", [0.0, 1.0, 1.5, -0.1])
def test_slo_rejects_invalid_target(target):
    with pytest.raises(ValueError):
        SLO(target)


def test_budget_half_consumed():
    # 1,000,000 events, 99.9% -> 1000 allowed bad; 500 bad = 50%
    b = compute_budget(999_500, 1_000_000, SLO(0.999))
    assert b.allowed_bad == pytest.approx(1000)
    assert b.consumed_ratio == pytest.approx(0.5)
    assert b.remaining_ratio == pytest.approx(0.5)
    assert b.sli == pytest.approx(0.9995)


def test_budget_overspent_is_negative_remaining():
    b = compute_budget(998_000, 1_000_000, SLO(0.999))
    assert b.consumed_ratio == pytest.approx(2.0)
    assert b.remaining_ratio == pytest.approx(-1.0)


def test_budget_no_traffic_has_no_sli():
    b = compute_budget(0, 0, SLO(0.999))
    assert b.sli is None and b.remaining_ratio == 1.0


def test_budget_rejects_good_greater_than_total():
    with pytest.raises(ValueError):
        compute_budget(11, 10, SLO(0.99))


def test_burn_rate_values():
    assert burn_rate(1, 1000, SLO(0.999)) == pytest.approx(1.0)
    assert burn_rate(0, 1000, SLO(0.999)) == 0.0
    assert burn_rate(144, 10_000, SLO(0.999)) == pytest.approx(14.4)
    assert burn_rate(0, 0, SLO(0.999)) is None
