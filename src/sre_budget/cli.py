from __future__ import annotations

import argparse
import json
import sys

from .models import SLO
from .policy import Policy
from .series import evaluate, load_csv

EXIT_ALLOWED, EXIT_BLOCKED, EXIT_NO_DATA, EXIT_ERROR = 0, 20, 30, 2


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sre-budget", description="Error budget deploy gate")
    p.add_argument("series", help="CSV with header ts,good,total")
    p.add_argument("--slo", type=float, default=99.9, help="target in percent (default 99.9)")
    p.add_argument("--window-days", type=int, default=30)
    p.add_argument("--change-type", default="feature",
                   help="feature|reliability|security|... (exempt types pass a freeze)")
    p.add_argument("--caution-remaining", type=float, default=0.25)
    p.add_argument("--no-freeze-on-page", action="store_true")
    p.add_argument("--json", action="store_true", help="machine-readable output")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        slo = SLO(round(args.slo / 100.0, 12), args.window_days)
        policy = Policy(args.caution_remaining, not args.no_freeze_on_page)
        budget, rules, decision = evaluate(load_csv(args.series), slo, policy, args.change_type)
    except (ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return EXIT_ERROR

    report = {
        "state": decision.state,
        "deploy_allowed": decision.deploy_allowed,
        "reasons": decision.reasons,
        "budget": {"sli": budget.sli, "total": budget.total, "bad": budget.bad,
                   "consumed_ratio": round(budget.consumed_ratio, 4),
                   "remaining_ratio": round(budget.remaining_ratio, 4)},
        "rules": [{"name": r.rule.name, "severity": r.rule.severity, "threshold": r.rule.threshold,
                   "long_burn": r.long_burn, "short_burn": r.short_burn, "firing": r.firing}
                  for r in rules],
    }
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"state={decision.state} deploy_allowed={decision.deploy_allowed}")
        if budget.sli is not None:
            print(f"sli={budget.sli:.5f} consumed={budget.consumed_ratio:.1%} remaining={budget.remaining_ratio:.1%}")
        for reason in decision.reasons:
            print(f"- {reason}")
    if decision.state == "NO_DATA":
        return EXIT_NO_DATA
    return EXIT_ALLOWED if decision.deploy_allowed else EXIT_BLOCKED


if __name__ == "__main__":
    raise SystemExit(main())
