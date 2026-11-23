from __future__ import annotations

from dataclasses import dataclass

from .models import SLO


@dataclass(frozen=True)
class BudgetStatus:
    total: int
    bad: int
    sli: float | None          # None when there is no traffic
    allowed_bad: float         # events the SLO tolerates for this traffic
    consumed_ratio: float      # bad / allowed_bad (1.0 = budget fully spent)
    remaining_ratio: float     # 1 - consumed_ratio (can be negative)


def compute_budget(good: int, total: int, slo: SLO) -> BudgetStatus:
    """Budget consumption for the observed traffic in the SLO window."""
    if total < 0 or good < 0 or good > total:
        raise ValueError("require 0 <= good <= total")
    bad = total - good
    if total == 0:
        return BudgetStatus(0, 0, None, 0.0, 0.0, 1.0)
    allowed = total * slo.budget_fraction
    consumed = bad / allowed
    return BudgetStatus(total, bad, good / total, allowed, consumed, 1.0 - consumed)
