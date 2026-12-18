"""Purpose:  The API description names the same actions, with the same required values, as the server.
Scope:    docs/api/openapi.yaml; ADR-001
"""

import re
from pathlib import Path

from apps.core.engines.commands import REGISTRY
from apps.plan.views import ACTIONS

# The API description.
OPENAPI = Path(__file__).resolve().parents[2] / "docs" / "api" / "openapi.yaml"
# One action line: the required values and the name.
ACTION = re.compile(r"required: \[type((?:, [^\]]+)?)\], properties: \{ type: \{ const: (\w+) \}")


def described(schema: str) -> dict[str, set]:
    """Required values of each action in one schema of the description."""
    # Text of that schema, up to the next one.
    text = OPENAPI.read_text(encoding="utf-8").split(f"\n    {schema}:\n")[1]
    # Schema names have four spaces.
    text = re.split(r"\n    \w+:", text)[0]
    # Name to values.
    return {name: {word.strip(' "') for word in keys.split(",")[1:]} for keys, name in ACTION.findall(text)}


def test_trade_actions_are_described_as_they_are():
    """Every trade action is in the description with its required values, and no other."""
    # From the code.
    assert described("TradeAction") == {name: set(command.required) for name, command in REGISTRY.items()}


def test_plan_actions_are_described():
    """Every LC plan action is in the description, and no other (D31)."""
    # Names only; the plan checks its values itself.
    assert set(described("PlanAction")) == set(ACTIONS)
