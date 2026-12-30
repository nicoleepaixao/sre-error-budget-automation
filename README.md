<div align="center">

# SRE Error Budget Automation

**Turn an SLO into two things: burn-rate alerts that page only when it matters and a deploy decision.**

![License](https://img.shields.io/badge/license-MIT-blue) ![Python](https://img.shields.io/badge/python-3.10%2B-blue)

**[Implementation guide (PDF)](docs/implementation-guide.pdf)**

</div>

---

## Overview

An SLO without a consequence is just a dashboard. This repository generates Prometheus multi-window, multi-burn-rate alert rules from SLOs written in YAML, and calculates how much error budget is left to decide whether a deploy may go ahead. Both work offline, without a cluster.

---

## Architecture

![Architecture](docs/arquitetura.svg)

- **Alerting (`slo_burn`):** SLO YAML to PrometheusRule manifests, plus an offline simulator and Alertmanager routing.
- **Policy (`sre_budget`):** good/total counts to budget, burn rate and `OPEN`, `CAUTION`, `FREEZE` or `NO_DATA`.

The math is explained in [docs/burn-rate-explained.md](docs/burn-rate-explained.md).

---

## Key Information

| Tier | Burn rate | Windows (long + short) | 30-day budget consumed | Route |
|---|---|---|---|---|
| fast | 14.4 | 1h + 5m | 2% | page |
| moderate | 6 | 6h + 30m | 5% | page |
| slow | 3 | 1d + 2h | 10% | ticket |
| chronic | 1 | 3d + 6h | 10% | ticket |

An alert or rule fires only when the long and the short window are both above the threshold.

---

## Tech Stack

| Tool | Use | Why |
|---|---|---|
| Python | both packages | small and easy to test |
| PyYAML | SLO definitions | readable and reviewable |
| Prometheus Operator format | generated rules | applies to common Kubernetes setups |
| GitHub Actions | tests, stale-file check, promtool | rules validated by the real parser |

---

## Getting Started

1. Install: `python3 -m venv .venv && . .venv/bin/activate && make install`
2. Describe a service in `slos/<service>.yaml`.
3. Generate the alert rules: `make generate`
4. Evaluate the budget: `python -m sre_budget samples/outage.csv`
5. Use it as a deploy gate:

```yaml
- run: python -m sre_budget metrics/last-30d.csv --change-type feature
```

Exit codes: `0` allowed, `20` frozen, `30` no data, `2` invalid input. `reliability` and `security` changes pass through a freeze.

The CSV header is `ts,good,total`, with ISO-8601 timestamps and timezone.

---

## Running Tests

```bash
make test     # all tests
make check    # fails if generated/ is out of date
make promtool-test   # needs promtool installed
```

| Scenario run by `promtool test rules` | Expected and observed |
|---|---|
| 6 hours at 0.05% errors | no alert |
| 20 minutes of total outage | critical page fires, then resolves after recovery |
| 0.4% errors (4x burn) | tickets only, no page |


---

## Project Structure

```text
slos/          SLO definitions (4 example services)
src/slo_burn/  rule generator and simulator
src/sre_budget/ budget, burn rate and policy
generated/     PrometheusRule manifests (committed and checked)
manifests/     Alertmanager routing
samples/       synthetic series
tests/         tests for both packages
```

---

## Features

- Recording rules for seven windows and four alert tiers.
- Fails closed when there is no data.
- Simulation of incidents, blips and slow degradation on synthetic traffic.

---

## Connect

[![GitHub](https://img.shields.io/badge/GitHub-nicoleepaixao-181717?style=for-the-badge&logo=github)](https://github.com/nicoleepaixao)

---

## Disclaimer

The alert rules are checked and exercised in CI by the Prometheus engine (`promtool check rules` and `promtool test rules`, availability SLO of the api-gateway example). They were not applied to a running cluster, and PagerDuty and Slack delivery were not tested. The Python simulator is an own re-implementation (1 sample per minute, no `for:`). Sample series are synthetic, metric names and runbook URLs in the examples are placeholders, and the thresholds are defaults to tune per service. The generator reads the Sloth `PrometheusServiceLevel` format but is not Sloth.

_Last updated: December 2026_
