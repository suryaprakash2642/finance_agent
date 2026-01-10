"""
Correlation Module (correlation.v1)

EPIC 5: Forensic Overrides (Correlation Engine + Rulebook)
Sprint 8

This module provides deterministic correlation-based score overrides:
- Rule DSL with conditions and actions
- Precedence ordering (Overrides > Caps > Floors > Adjustments)
- V1 Rulebook with 10-15 financial rules
- Full traceability for every override

A2 LOCKED SPECIFICATION:
- Score pipeline: Base → Agent Adjustments → Correlation Overrides → Unresolved Penalty
- No silent overrides (every delta has rule_id + evidence_refs)
- Deterministic and logged
"""

from .models import (
    # Enums
    RuleSeverity,
    RuleAction,
    ConditionOperator,
    # Models
    RuleCondition,
    CorrelationRule,
    OverrideTrace,
    CorrelationResult,
)

from .engine import (
    CorrelationEngine,
)

from .rulebook import (
    V1_RULEBOOK,
    get_rulebook,
)

from .tracer import (
    OverrideTracer,
)

__all__ = [
    # Enums
    "RuleSeverity",
    "RuleAction",
    "ConditionOperator",
    # Models
    "RuleCondition",
    "CorrelationRule",
    "OverrideTrace",
    "CorrelationResult",
    # Engine
    "CorrelationEngine",
    # Rulebook
    "V1_RULEBOOK",
    "get_rulebook",
    # Tracer
    "OverrideTracer",
]

__version__ = "correlation.v1"
