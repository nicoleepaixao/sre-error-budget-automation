from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from .models import SLO, Sample

EPS = 1e-9  # tolerance so a burn exactly at the threshold still fires


@dataclass(frozen=True)
class BurnRule:
    """Multi-window burn-rate rule: fires only if BOTH windows burn >= threshold."""
    name: str
    severity: str               # "page" or "ticket"
    threshold: float
    long_window: timedelta
    short_window: timedelta


# Defaults follow the multiwindow, multi-burn-rate table from the Google SRE
# Workbook (alerting on SLOs) for a 30-day window.
DEFAULT_RULES: tuple[BurnRule, ...] = (
    BurnRule("fast-burn", "page", 14.4, timedelta(hours=1), timedelta(minutes=5)),
    BurnRule("medium-burn", "page", 6.0, timedelta(hours=6), timedelta(minutes=30)),
    BurnRule("slow-burn", "ticket", 3.0, timedelta(days=1), timedelta(hours=2)),
    BurnRule("drift", "ticket", 1.0, timedelta(days=3), timedelta(hours=6)),
)


def burn_rate(bad: int, total: int, slo: SLO) -> float | None:
    """Error rate divided by the allowed error rate. 1.0 = spending exactly on budget.
    None when there is no traffic (no data is not the same as zero errors)."""
    if total == 0:
        return None
    return (bad / total) / slo.budget_fraction


def window_burn(samples: Iterable[Sample], now: datetime, window: timedelta, slo: SLO) -> float | None:
    bad = total = 0
    for s in samples:
        if now - window < s.ts <= now:
            bad += s.bad
            total += s.total
    return burn_rate(bad, total, slo)


@dataclass(frozen=True)
class RuleResult:
    rule: BurnRule
    long_burn: float | None
    short_burn: float | None
    firing: bool


def evaluate_rules(samples: list[Sample], now: datetime, slo: SLO,
                   rules: Iterable[BurnRule] = DEFAULT_RULES) -> list[RuleResult]:
    out = []
    for r in rules:
        lb = window_burn(samples, now, r.long_window, slo)
        sb = window_burn(samples, now, r.short_window, slo)
        firing = lb is not None and sb is not None and lb >= r.threshold - EPS and sb >= r.threshold - EPS
        out.append(RuleResult(r, lb, sb, firing))
    return out
