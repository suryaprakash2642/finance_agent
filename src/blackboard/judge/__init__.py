"""
Judge Module (judge.v1)

EPIC 6: Executive Summary Judge (IC Memo Output)
Sprint 8

This module provides memo-grade judge output:
- Judge decision rubric with required sections
- Kill-switch monitoring checklist
- Full audit bundle generation

A2 LOCKED OUTPUT CONTRACT:
- score, confidence, state, manual_review_required
- thesis, anti_thesis, spof, kill_switches
"""

from .models import (
    # Enums
    ConvictionLevel,
    UncertaintySource,
    KillSwitchStatus,
    # Models
    KillSwitch,
    JudgeDecision,
    EvidenceMapping,
    AuditBundle,
)

from .decision import (
    JudgeDecisionBuilder,
)

from .kill_switch import (
    FAILURE_MODES,
    KillSwitchGenerator,
)

from .audit import (
    AuditBundleGenerator,
)

__all__ = [
    # Enums
    "ConvictionLevel",
    "UncertaintySource",
    "KillSwitchStatus",
    # Models
    "KillSwitch",
    "JudgeDecision",
    "EvidenceMapping",
    "AuditBundle",
    # Decision Builder
    "JudgeDecisionBuilder",
    # Kill-Switch
    "FAILURE_MODES",
    "KillSwitchGenerator",
    # Audit
    "AuditBundleGenerator",
]

__version__ = "judge.v1"
