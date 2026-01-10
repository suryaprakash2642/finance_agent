"""
Governance Models (governance.v1)

EPIC 3: Hypothesis Governance + Lifecycle
Story 3.1: Hypothesis Budgets + Min Confidence Gate
Story 3.3: Evidence Standard for Critical Claims
Story 3.4: Evidence Reference Validator

This module defines configuration and result models for
hypothesis governance.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import List, Literal, Optional
from pydantic import BaseModel, Field


# ============================================================================
# ENUMS
# ============================================================================

class HypothesisRouting(str, Enum):
    """Routing decision for hypothesis after validation."""
    ACCEPT = "accept"                   # Proceed to debate
    EVIDENCE_NEEDED = "evidence_needed" # Route to evidence queue
    REJECT = "reject"                   # Block from entering system
    A1_TRIGGER = "a1_trigger"           # Route to A1 Evidence Trigger path


# ============================================================================
# CONFIGURATION MODELS
# ============================================================================

class HypothesisBudget(BaseModel):
    """
    Per-agent hypothesis budget configuration.
    
    Story 3.1: Hypothesis Budgets + Min Confidence Gate
    
    Controls:
    - Maximum hypotheses an agent can write per run
    - Minimum confidence threshold for acceptance
    - Routing for low-confidence claims
    
    Example:
        >>> budget = HypothesisBudget(
        ...     max_hypotheses_per_agent=5,
        ...     min_confidence_threshold=0.6,
        ... )
    """
    
    max_hypotheses_per_agent: int = Field(
        default=5,
        ge=1,
        le=20,
        description="Maximum hypotheses per analyst agent per run"
    )
    
    min_confidence_threshold: float = Field(
        default=0.6,
        ge=0.0,
        le=1.0,
        description="Minimum confidence for direct acceptance"
    )
    
    low_confidence_routing: HypothesisRouting = Field(
        default=HypothesisRouting.EVIDENCE_NEEDED,
        description="Where to route low-confidence hypotheses"
    )
    
    budget_overflow_routing: HypothesisRouting = Field(
        default=HypothesisRouting.REJECT,
        description="What to do when budget exceeded"
    )


class EvidenceStandard(BaseModel):
    """
    Evidence requirements for hypothesis claims.
    
    Story 3.3: Evidence Standard for Critical Claims
    
    Defines minimum evidence thresholds and critical
    claim detection keywords.
    
    Example:
        >>> standard = EvidenceStandard(
        ...     min_evidence_refs=2,
        ...     critical_claim_keywords=["red flag", "material weakness"],
        ... )
    """
    
    min_evidence_refs: int = Field(
        default=2,
        ge=1,
        description="Minimum evidence references required"
    )
    
    min_linked_facts: int = Field(
        default=1,
        ge=1,
        description="Minimum linked facts required"
    )
    
    min_evidence_for_critical: int = Field(
        default=3,
        ge=1,
        description="Minimum evidence refs for CRITICAL claims"
    )
    
    critical_claim_keywords: List[str] = Field(
        default_factory=lambda: [
            "critical",
            "red flag",
            "material weakness",
            "going concern",
            "fraud",
            "misstatement",
            "high risk",
            "severe",
            "significant deficiency",
        ],
        description="Keywords that indicate critical claims"
    )
    
    route_critical_without_evidence: HypothesisRouting = Field(
        default=HypothesisRouting.A1_TRIGGER,
        description="Routing for critical claims lacking evidence"
    )


# ============================================================================
# RESULT MODELS
# ============================================================================

class BudgetCheckResult(BaseModel):
    """
    Result of hypothesis budget check.
    
    Story 3.1: Hypothesis Budgets + Min Confidence Gate
    """
    
    agent_id: str = Field(
        ...,
        description="Agent ID being checked"
    )
    
    current_count: int = Field(
        ...,
        ge=0,
        description="Current hypothesis count for agent"
    )
    
    max_allowed: int = Field(
        ...,
        description="Maximum hypotheses allowed"
    )
    
    budget_remaining: int = Field(
        ...,
        description="Remaining budget (can be negative if over)"
    )
    
    is_within_budget: bool = Field(
        ...,
        description="True if agent can write more hypotheses"
    )
    
    routing: HypothesisRouting = Field(
        default=HypothesisRouting.ACCEPT,
        description="Suggested routing based on budget"
    )


class ConfidenceGateResult(BaseModel):
    """
    Result of confidence gate check.
    
    Story 3.1: Min Confidence Gate
    """
    
    hypothesis_id: str = Field(
        ...,
        description="Hypothesis ID being checked"
    )
    
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Hypothesis confidence score"
    )
    
    threshold: float = Field(
        ...,
        description="Confidence threshold applied"
    )
    
    passes_gate: bool = Field(
        ...,
        description="True if confidence meets threshold"
    )
    
    routing: HypothesisRouting = Field(
        ...,
        description="Routing decision"
    )


class EvidenceValidationResult(BaseModel):
    """
    Result of evidence standard validation.
    
    Story 3.3: Evidence Standard for Critical Claims
    """
    
    hypothesis_id: str = Field(
        ...,
        description="Hypothesis ID being validated"
    )
    
    is_critical_claim: bool = Field(
        default=False,
        description="True if claim detected as critical"
    )
    
    matched_keywords: List[str] = Field(
        default_factory=list,
        description="Critical keywords found in claim"
    )
    
    evidence_count: int = Field(
        ...,
        ge=0,
        description="Number of evidence refs provided"
    )
    
    required_evidence: int = Field(
        ...,
        description="Evidence refs required for this claim"
    )
    
    meets_standard: bool = Field(
        ...,
        description="True if evidence meets requirement"
    )
    
    routing: HypothesisRouting = Field(
        ...,
        description="Routing decision"
    )
    
    violations: List[str] = Field(
        default_factory=list,
        description="List of evidence standard violations"
    )


class ReferenceValidationResult(BaseModel):
    """
    Result of reference validation.
    
    Story 3.4: Evidence Reference Validator
    """
    
    hypothesis_id: str = Field(
        ...,
        description="Hypothesis ID being validated"
    )
    
    linked_facts_valid: bool = Field(
        ...,
        description="True if all linked facts exist"
    )
    
    missing_fact_ids: List[str] = Field(
        default_factory=list,
        description="Fact IDs that don't exist in store"
    )
    
    evidence_refs_valid: bool = Field(
        ...,
        description="True if evidence refs are present"
    )
    
    is_orphan: bool = Field(
        ...,
        description="True if hypothesis has invalid references"
    )
    
    can_enter_debate: bool = Field(
        ...,
        description="True if hypothesis can proceed to debate"
    )
    
    can_enter_judge: bool = Field(
        ...,
        description="True if hypothesis can be used by judge"
    )
    
    blocking_reasons: List[str] = Field(
        default_factory=list,
        description="Reasons hypothesis is blocked"
    )


class ValidationResult(BaseModel):
    """
    Comprehensive validation result for a hypothesis.
    
    Combines budget, confidence, evidence, and reference checks.
    """
    
    hypothesis_id: str = Field(
        ...,
        description="Hypothesis ID"
    )
    
    is_valid: bool = Field(
        ...,
        description="True if hypothesis passes all checks"
    )
    
    routing: HypothesisRouting = Field(
        ...,
        description="Final routing decision"
    )
    
    budget_result: Optional[BudgetCheckResult] = None
    confidence_result: Optional[ConfidenceGateResult] = None
    evidence_result: Optional[EvidenceValidationResult] = None
    reference_result: Optional[ReferenceValidationResult] = None
    
    violations: List[str] = Field(
        default_factory=list,
        description="All violations found"
    )
    
    checked_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When validation was performed"
    )
    
    def add_violation(self, violation: str) -> None:
        """Add a violation message."""
        self.violations.append(violation)
