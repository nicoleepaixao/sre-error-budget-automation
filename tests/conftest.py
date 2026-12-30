from pathlib import Path

import pytest
import yaml

from slo_burn.generator import plain_rule_file
from slo_burn.model import load_service_level

ROOT = Path(__file__).resolve().parent.parent
SLO_FILES = sorted((ROOT / "slos").glob("*.yaml"))


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def api_gateway_groups():
    return plain_rule_file(load_service_level(ROOT / "slos" / "api-gateway.yaml"))["groups"]
