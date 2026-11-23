from pathlib import Path

import pytest

from sre_budget import SLO, evaluate, load_csv
from sre_budget.cli import main

SAMPLES = Path(__file__).resolve().parent.parent / "samples"

# scenario -> (state, exit code, names of firing rules)
EXPECTED = {
    "healthy": ("OPEN", 0, set()),
    "slow_burn": ("CAUTION", 0, {"slow-burn", "drift"}),
    "exhausted": ("FREEZE", 20, set()),
    "outage": ("FREEZE", 20, {"fast-burn", "medium-burn", "slow-burn", "drift"}),
}


@pytest.mark.parametrize("name", EXPECTED)
def test_scenarios(name, capsys):
    state, code, firing = EXPECTED[name]
    _, rules, decision = evaluate(load_csv(SAMPLES / f"{name}.csv"), SLO(0.999))
    assert decision.state == state
    assert {r.rule.name for r in rules if r.firing} == firing
    assert main([str(SAMPLES / f"{name}.csv")]) == code


def test_outage_budget_not_exhausted_but_frozen_by_burn_rate():
    budget, _, d = evaluate(load_csv(SAMPLES / "outage.csv"), SLO(0.999))
    assert budget.remaining_ratio > 0 and d.state == "FREEZE"


def test_exempt_change_passes_in_cli():
    assert main([str(SAMPLES / "exhausted.csv"), "--change-type", "reliability"]) == 0


def test_json_output(capsys):
    import json
    main([str(SAMPLES / "healthy.csv"), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["state"] == "OPEN" and len(out["rules"]) == 4


def test_bad_inputs_return_error(tmp_path, capsys):
    assert main([str(tmp_path / "missing.csv")]) == 2
    bad = tmp_path / "bad.csv"
    bad.write_text("ts,good,total\n2026-01-01T00:00:00Z,5,3\n")
    assert main([str(bad)]) == 2
    nohdr = tmp_path / "nohdr.csv"
    nohdr.write_text("a,b\n1,2\n")
    assert main([str(nohdr)]) == 2
    naive = tmp_path / "naive.csv"
    naive.write_text("ts,good,total\n2026-01-01T00:00:00,1,1\n")
    assert main([str(naive)]) == 2
    assert main([str(SAMPLES / "healthy.csv"), "--slo", "100"]) == 2


def test_no_data_exit_code(tmp_path):
    f = tmp_path / "zero.csv"
    f.write_text("ts,good,total\n2026-01-01T00:00:00Z,0,0\n")
    assert main([str(f)]) == 30
