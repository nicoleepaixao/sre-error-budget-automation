"""SLO definition loading and validation (Sloth-style PrometheusServiceLevel)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List

import yaml

NAME_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")
ALERT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
LABEL_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
# Set by the generator from the burn tier; users cannot override them.
RESERVED_LABELS = {"severity", "route", "burn_tier", "slo_service", "slo_name"}
WINDOW_PLACEHOLDER = "{{.window}}"


class SLOError(ValueError):
    """Invalid SLO definition."""


@dataclass
class SLO:
    service: str
    name: str
    objective: float  # percent, e.g. 99.9
    error_query: str
    total_query: str
    alert_name: str
    alert_labels: Dict[str, str] = field(default_factory=dict)
    alert_annotations: Dict[str, str] = field(default_factory=dict)
    service_labels: Dict[str, str] = field(default_factory=dict)

    @property
    def error_budget(self) -> float:
        """Allowed error ratio, e.g. 0.001 for 99.9%."""
        return round(1 - self.objective / 100, 12)


@dataclass
class ServiceLevel:
    service: str
    namespace: str
    slos: List[SLO]
    source: str = ""


def _need(cond: bool, msg: str, src: str) -> None:
    if not cond:
        raise SLOError(f"{src}: {msg}")


def parse_service_level(doc: dict, source: str = "<memory>") -> ServiceLevel:
    _need(isinstance(doc, dict), "document must be a mapping", source)
    _need(str(doc.get("apiVersion", "")).startswith("sloth.slok.dev/"),
          "apiVersion must be sloth.slok.dev/v1", source)
    _need(doc.get("kind") == "PrometheusServiceLevel",
          "kind must be PrometheusServiceLevel", source)
    meta = doc.get("metadata") or {}
    spec = doc.get("spec") or {}
    service = spec.get("service")
    _need(isinstance(service, str) and NAME_RE.match(service),
          "spec.service must match [a-z0-9-]+", source)
    svc_labels = {str(k): str(v) for k, v in (spec.get("labels") or {}).items()}
    raw = spec.get("slos")
    _need(isinstance(raw, list) and raw, "spec.slos must be a non-empty list", source)

    slos: List[SLO] = []
    seen = set()
    for i, s in enumerate(raw):
        where = f"{source}: slos[{i}]"
        name = s.get("name")
        _need(isinstance(name, str) and NAME_RE.match(name), f"{where}.name must match [a-z0-9-]+", "")
        _need(name not in seen, f"{where}: duplicate slo name {name!r}", "")
        seen.add(name)
        obj = s.get("objective")
        _need(isinstance(obj, (int, float)) and not isinstance(obj, bool) and 0 < obj < 100,
              f"{where}.objective must be a number in (0, 100)", "")
        events = (s.get("sli") or {}).get("events") or {}
        for key in ("errorQuery", "totalQuery"):
            q = events.get(key)
            _need(isinstance(q, str) and q.strip(), f"{where}.sli.events.{key} is required", "")
            _need(WINDOW_PLACEHOLDER in q, f"{where}.sli.events.{key} must contain {WINDOW_PLACEHOLDER}", "")
        alerting = s.get("alerting") or {}
        alert = alerting.get("name")
        _need(isinstance(alert, str) and ALERT_RE.match(alert),
              f"{where}.alerting.name must be a valid alert name", "")
        labels = {str(k): str(v) for k, v in (alerting.get("labels") or {}).items()}
        for k in labels:
            _need(LABEL_RE.match(k), f"{where}.alerting.labels: invalid label name {k!r}", "")
            _need(k not in RESERVED_LABELS,
                  f"{where}.alerting.labels: {k!r} is reserved (set by the burn tier)", "")
        slos.append(SLO(
            service=service, name=name, objective=float(obj),
            error_query=events["errorQuery"].strip(), total_query=events["totalQuery"].strip(),
            alert_name=alert, alert_labels=labels,
            alert_annotations={str(k): str(v) for k, v in (alerting.get("annotations") or {}).items()},
            service_labels=svc_labels,
        ))
    return ServiceLevel(service=service, namespace=str(meta.get("namespace", "monitoring")),
                        slos=slos, source=source)


def load_service_level(path: Path) -> ServiceLevel:
    with open(path, encoding="utf-8") as fh:
        try:
            doc = yaml.safe_load(fh)
        except yaml.YAMLError as exc:
            raise SLOError(f"{path}: invalid YAML: {exc}") from exc
    return parse_service_level(doc, str(path))
