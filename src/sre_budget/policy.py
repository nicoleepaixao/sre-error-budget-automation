from __future__ import annotations

from dataclasses import dataclass, field

from .budget import BudgetStatus
from .burn import RuleResult

OPEN, CAUTION, FREEZE, NO_DATA = "OPEN", "CAUTION", "FREEZE", "NO_DATA"
# Change types allowed through a freeze by default: they reduce risk.
DEFAULT_EXEMPT = ("reliability", "security")


@dataclass(frozen=True)
class Policy:
    caution_remaining: float = 0.25     # CAUTION when less than 25% of budget is left
    freeze_on_page: bool = True         # a firing "page" rule also freezes
    exempt_change_types: tuple[str, ...] = DEFAULT_EXEMPT


@dataclass(frozen=True)
class Decision:
    state: str
    deploy_allowed: bool
    reasons: list[str] = field(default_factory=list)


def decide(budget: BudgetStatus, rules: list[RuleResult], policy: Policy = Policy(),
           change_type: str = "feature") -> Decision:
    reasons: list[str] = []
    if budget.sli is None:
        # Fail closed: without data we cannot claim the budget is healthy.
        return Decision(NO_DATA, False, ["no traffic in the SLO window"])

    firing = [r for r in rules if r.firing]
    state = OPEN
    if budget.remaining_ratio <= 1e-9:
        state = FREEZE
        reasons.append(f"budget exhausted ({budget.consumed_ratio:.0%} consumed)")
    elif budget.remaining_ratio < policy.caution_remaining:
        state = CAUTION
        reasons.append(f"only {budget.remaining_ratio:.0%} of budget left")

    for r in firing:
        reasons.append(f"rule {r.rule.name} firing ({r.rule.severity}, burn>={r.rule.threshold})")
        if r.rule.severity == "page" and policy.freeze_on_page:
            state = FREEZE
        elif state == OPEN:
            state = CAUTION

    allowed = state != FREEZE
    if state == FREEZE and change_type in policy.exempt_change_types:
        allowed = True
        reasons.append(f"change type '{change_type}' is exempt from the freeze")
    return Decision(state, allowed, reasons)
