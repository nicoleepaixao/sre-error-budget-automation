"""CLI: slo-burn-gen generate|check SLO_DIR OUT_DIR."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict

from .generator import dump, plain_rule_file, prometheus_rule
from .model import SLOError, load_service_level


def render_all(slo_dir: Path, fmt: str = "crd") -> Dict[str, str]:
    files = sorted(slo_dir.glob("*.yaml"))
    if not files:
        raise SLOError(f"no *.yaml files in {slo_dir}")
    out: Dict[str, str] = {}
    for f in files:
        sl = load_service_level(f)
        doc = prometheus_rule(sl) if fmt == "crd" else plain_rule_file(sl)
        name = f"{sl.service}-rules.yaml"
        if name in out:
            raise SLOError(f"duplicate service {sl.service!r} in {f}")
        out[name] = dump(doc)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="slo-burn-gen", description=__doc__)
    p.add_argument("command", choices=["generate", "check"])
    p.add_argument("slo_dir", type=Path)
    p.add_argument("out_dir", type=Path)
    p.add_argument("--format", choices=["crd", "plain"], default="crd",
                   help="crd = PrometheusRule (default); plain = Prometheus rule file")
    args = p.parse_args(argv)
    try:
        rendered = render_all(args.slo_dir, args.format)
    except SLOError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.command == "generate":
        args.out_dir.mkdir(parents=True, exist_ok=True)
        for name, text in rendered.items():
            (args.out_dir / name).write_text(text, encoding="utf-8")
            print(f"wrote {args.out_dir / name}")
        return 0

    # check: fail if committed output differs from what the generator would produce
    bad = 0
    for name, text in rendered.items():
        path = args.out_dir / name
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            print(f"out of date: {path}", file=sys.stderr)
            bad += 1
    extra = {f.name for f in args.out_dir.glob("*.yaml")} - set(rendered) if args.out_dir.exists() else set()
    for name in sorted(extra):
        print(f"stale file: {args.out_dir / name}", file=sys.stderr)
        bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
