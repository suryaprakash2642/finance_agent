"""
Hypothesis Governance Module (bb.v1)

EPIC 3: Hypothesis Governance + Lifecycle
Sprint 4-5

This module provides governance controls for hypotheses:
- Budget enforcement (max hypotheses per agent)
- Confidence gates (min confidence routing)
- Evidence standards for critical claims
- Reference validation (prevent orphan hypotheses)

LOCKED RULES:
- Each analyst writes up to N hypotheses
- Low-confidence → "evidence needed" queue
- Critical claims require min evidence items
- Orphan hypotheses blocked from judge/debate
"""

from .models import (
    # Configuration
    HypothesisBudget,
    EvidenceStandard,
    # Results
    ValidationResult,
    BudgetCheckResult,
    EvidenceValidationResult,
    ReferenceValidationResult,
    # Routing
    HypothesisRouting,
)

from .budget import (
    HypothesisBudgetEnforcer,
)

from .evidence import (
    EvidenceValidator,
    is_critical_claim,
)

from .reference import (
    ReferenceValidator,
)

__all__ = [
    # Configuration
    "HypothesisBudget",
    "EvidenceStandard",
    # Results
    "ValidationResult",
    "BudgetCheckResult",
    "EvidenceValidationResult",
    "ReferenceValidationResult",
    # Routing
    "HypothesisRouting",
    # Enforcers
    "HypothesisBudgetEnforcer",
    "EvidenceValidator",
    "is_critical_claim",
    "ReferenceValidator",
]

__version__ = "governance.v1"
