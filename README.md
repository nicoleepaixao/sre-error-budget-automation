# SRE error budget automation

Burn-rate alerts and a deploy decision generated from the same service level objective.

**Status:** tests and Prometheus scenarios run in CI on every push; alerts were seen firing and resolving in the Prometheus engine. Not applied to a running cluster.

![SRE error budget automation overview](docs/architecture-overview.png)

**[Architecture diagrams (PDF)](docs/architecture-diagrams.pdf):** overview, alert tiers, deploy decision and checks in CI.

**[Implementation guide (PDF)](docs/implementation-guide.pdf):** error budget fundamentals, worked scenarios, design, generated rules, deploy policy, adoption and what was tested.

## How it works

| Path | Route |
|---|---|
| Alerting | SLO in YAML, `slo_burn`, PrometheusRule manifests, Prometheus, Alertmanager, page or ticket |
| Deploying | good and total counts, `sre_budget`, `OPEN`, `CAUTION`, `FREEZE` or `NO_DATA` |

## Alert tiers

| Tier | Burn rate | Windows (long + short) | 30-day budget consumed | Route |
|---|---|---|---|---|
| fast | 14.4 | 1h + 5m | 2% | page |
| moderate | 6 | 6h + 30m | 5% | page |
| slow | 3 | 1d + 2h | 10% | ticket |
| chronic | 1 | 3d + 6h | 10% | ticket |

An alert fires only when the long and the short window are both above the threshold. The math is in [docs/burn-rate-explained.md](docs/burn-rate-explained.md).

## Deploy policy

| State | When | Deploy | Exit code |
|---|---|---|---|
| `NO_DATA` | no traffic in the window | blocked | 30 |
| `FREEZE` | budget exhausted or a page rule firing | blocked, except reliability and security changes | 20 (0 when exempt) |
| `CAUTION` | less than 25% left or a ticket rule firing | allowed | 0 |
| `OPEN` | none of the above | allowed | 0 |

## Usage

```bash
python3 -m venv .venv && . .venv/bin/activate
make install
make generate                              # rules from slos/*.yaml
python -m sre_budget samples/outage.csv    # deploy decision
```

As a pipeline gate:

```yaml
- run: python -m sre_budget metrics/last-30d.csv --change-type feature
```

The CSV header is `ts,good,total`, with ISO-8601 timestamps and timezone.

## Testing

```bash
make test            # all tests
make check           # fails if generated/ is out of date
make promtool-test   # needs promtool installed
```

| Scenario run by `promtool test rules` | Expected and observed |
|---|---|
| 6 hours at 0.05% errors | no alert |
| 20 minutes of total outage | critical page fires, then resolves after recovery |
| 0.4% errors (4x burn) | tickets only, no page |

## Cost

No cloud resource is created. In a cluster, the recording rules add series and evaluation load to Prometheus.

## Limitations

- The manifests were not applied to a running cluster; PagerDuty and Slack delivery were not tested.
- Services with little traffic can cross a threshold with a handful of errors.
- The Python simulator is a re-implementation (one sample per minute, no `for:`).
- Sample series are synthetic; metric names and runbook addresses are placeholders, and thresholds are defaults to tune.
- The generator reads the Sloth `PrometheusServiceLevel` format but is not Sloth.

## License

[MIT](LICENSE)
