"""
Judge Models (judge.v1)

EPIC 6: Executive Summary Judge (IC Memo Output)
Story 6.1: Judge Decision Rubric + Output Contract
Story 6.2: Kill-Switch Monitoring Checklist
Story 6.3: Audit Bundle Generator

This module defines all models for the judge framework.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from ..constants import ConsensusState
from ..models import OverrideRecord


# ============================================================================
# ENUMS
# ============================================================================

class ConvictionLevel(str, Enum):
    """
    Conviction level based on score and confidence.
    
    Story 6.1: Required conviction section.
    """
    HIGH = "high"           # Score 80-100, confidence >= 0.8
    MEDIUM = "medium"       # Score 50-79, or lower confidence
    LOW = "low"             # Score 20-49, or significant uncertainty
    VERY_LOW = "very_low"   # Score 0-19, or major issues


class UncertaintySource(str, Enum):
    """
    Sources of uncertainty in the analysis.
    
    Story 6.1: Required uncertainty section.
    """
    DATA_QUALITY = "data_quality"              # Low quality or stale data
    DEBATE_DISAGREEMENT = "debate_disagreement"  # Analyst vs critic gap
    EVIDENCE_GAP = "evidence_gap"              # Insufficient evidence
    BENCHMARK_MISSING = "benchmark_missing"    # No sector benchmark
    CORRELATION_OVERRIDE = "correlation_override"  # Override applied
    UNRESOLVED_ATTACKS = "unresolved_attacks"  # Open attacks


class KillSwitchStatus(str, Enum):
    """
    Status of a kill-switch indicator.
    
    Story 6.2: Indicator status.
    """
    SAFE = "safe"           # Well within threshold
    WARNING = "warning"     # Approaching threshold
    TRIGGERED = "triggered" # Threshold breached


# ============================================================================
# KILL-SWITCH MODEL
# ============================================================================

class KillSwitch(BaseModel):
    """
    Kill-switch monitoring indicator.
    
    Story 6.2: Leading indicators mapped to failure modes.
    
    Example:
        >>> ks = KillSwitch(
        ...     indicator="quick_ratio",
        ...     failure_mode="liquidity_crisis",
        ...     current_value=0.4,
        ...     threshold=0.5,
        ...     status=KillSwitchStatus.TRIGGERED,
        ... )
    """
    
    indicator: str = Field(
        ...,
        description="Name of the indicator (e.g., 'quick_ratio')"
    )
    
    failure_mode: str = Field(
        ...,
        description="Failure mode this indicator maps to"
    )
    
    current_value: Optional[float] = Field(
        None,
        description="Current value of the indicator"
    )
    
    threshold: float = Field(
        ...,
        description="Threshold that triggers the kill-switch"
    )
    
    direction: str = Field(
        default="below",
        pattern="^(below|above)$",
        description="'below' = triggered when value < threshold"
    )
    
    status: KillSwitchStatus = Field(
        ...,
        description="Current status of this kill-switch"
    )
    
    monitoring_note: str = Field(
        default="",
        description="Note for ongoing monitoring"
    )
    
    def to_display_string(self) -> str:
        """Format for display in final output."""
        status_emoji = {
            KillSwitchStatus.SAFE: "✓",
            KillSwitchStatus.WARNING: "⚠",
            KillSwitchStatus.TRIGGERED: "✗",
        }
        value_str = f"{self.current_value:.2f}" if self.current_value else "N/A"
        return f"[{status_emoji[self.status]}] {self.indicator}: {value_str} (threshold: {self.direction} {self.threshold})"


# ============================================================================
# EVIDENCE MAPPING MODEL
# ============================================================================

class EvidenceMapping(BaseModel):
    """
    Mapping of claims to supporting evidence.
    
    Story 6.3: Evidence map for audit bundle.
    """
    
    claim_id: str = Field(
        ...,
        description="Hypothesis or claim ID"
    )
    
    claim_text: str = Field(
        ...,
        description="Text of the claim"
    )
    
    evidence_refs: List[str] = Field(
        default_factory=list,
        description="References to supporting evidence"
    )
    
    fact_ids: List[str] = Field(
        default_factory=list,
        description="IDs of linked facts"
    )
    
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence in this claim"
    )


# ============================================================================
# TIMELINE EVENT MODEL
# ============================================================================

class TimelineEventType(str, Enum):
    """Types of events in the audit timeline."""
    FACT_ADDED = "fact_added"
    HYPOTHESIS_CREATED = "hypothesis_created"
    ATTACK_MADE = "attack_made"
    RESOLUTION_REACHED = "resolution_reached"
    OVERRIDE_APPLIED = "override_applied"
    DECISION_MADE = "decision_made"


class AuditTimelineEvent(BaseModel):
    """
    Single event in the audit timeline.
    
    Story 6.3: Blackboard timeline.
    """
    
    event_type: TimelineEventType = Field(
        ...,
        description="Type of event"
    )
    
    timestamp: datetime = Field(
        ...,
        description="When event occurred"
    )
    
    entry_id: str = Field(
        ...,
        description="ID of the related entry"
    )
    
    summary: str = Field(
        ...,
        description="Brief summary of the event"
    )
    
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional event details"
    )


# ============================================================================
# AUDIT BUNDLE MODEL
# ============================================================================

class AuditBundle(BaseModel):
    """
    Complete audit bundle for a run.
    
    Story 6.3: Produce evidence map + blackboard timeline + rule triggers.
    """
    
    run_id: str = Field(
        ...,
        description="Run identifier"
    )
    
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When bundle was generated"
    )
    
    evidence_map: List[EvidenceMapping] = Field(
        default_factory=list,
        description="Mapping of claims to evidence"
    )
    
    timeline: List[AuditTimelineEvent] = Field(
        default_factory=list,
        description="Chronological event timeline"
    )
    
    rule_triggers: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Correlation rules that triggered"
    )
    
    facts_count: int = Field(
        default=0,
        description="Total facts in run"
    )
    
    hypotheses_count: int = Field(
        default=0,
        description="Total hypotheses in run"
    )
    
    attacks_count: int = Field(
        default=0,
        description="Total attacks in run"
    )
    
    resolutions_count: int = Field(
        default=0,
        description="Total resolutions in run"
    )
    
    @property
    def summary(self) -> str:
        """Generate summary string."""
        return (
            f"Audit Bundle: {self.run_id}\n"
            f"  Facts: {self.facts_count}, Hypotheses: {self.hypotheses_count}\n"
            f"  Attacks: {self.attacks_count}, Resolutions: {self.resolutions_count}\n"
            f"  Evidence mappings: {len(self.evidence_map)}\n"
            f"  Timeline events: {len(self.timeline)}\n"
            f"  Rule triggers: {len(self.rule_triggers)}"
        )


# ============================================================================
# JUDGE DECISION MODEL
# ============================================================================

class JudgeDecision(BaseModel):
    """
    Complete judge decision output.
    
    Story 6.1: Judge Decision Rubric + Output Contract.
    
    Consumes: resolved + unresolved + overrides + benchmarks
    Outputs: bull/bear thesis, conviction, uncertainty + A2 required fields
    """
    
    # A2 Required Output Contract
    score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Final score (0-100 scale)"
    )
    
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence in the decision (0.0-1.0)"
    )
    
    state: ConsensusState = Field(
        ...,
        description="Consensus state: CONSENSUS/WEIGHTED/UNRESOLVED"
    )
    
    manual_review_required: bool = Field(
        ...,
        description="Whether manual review is required (A1 triggers)"
    )
    
    # Story 6.1: Required thesis sections
    bull_thesis: str = Field(
        ...,
        description="Bull case / positive investment thesis"
    )
    
    bear_thesis: str = Field(
        ...,
        description="Bear case / negative investment thesis"
    )
    
    conviction: ConvictionLevel = Field(
        ...,
        description="Conviction level based on score/confidence"
    )
    
    uncertainty_sources: List[UncertaintySource] = Field(
        default_factory=list,
        description="Sources of uncertainty in analysis"
    )
    
    spof: str = Field(
        ...,
        description="Single point of failure analysis"
    )
    
    # Story 6.2: Kill-switch checklist
    kill_switches: List[KillSwitch] = Field(
        default_factory=list,
        description="Kill-switch monitoring indicators"
    )
    
    # Forensic trace
    overrides_applied: List[OverrideRecord] = Field(
        default_factory=list,
        description="List of correlation rule overrides applied"
    )
    
    # Story 6.3: Audit bundle reference
    audit_bundle: Optional[AuditBundle] = Field(
        None,
        description="Full audit bundle for this decision"
    )
    
    # Metadata
    run_id: str = Field(
        ...,
        description="Run identifier"
    )
    
    generated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When decision was generated"
    )
    
    def get_kill_switch_summary(self) -> str:
        """Get formatted kill-switch summary."""
        if not self.kill_switches:
            return "No kill-switches configured"
        
        triggered = [k for k in self.kill_switches if k.status == KillSwitchStatus.TRIGGERED]
        warnings = [k for k in self.kill_switches if k.status == KillSwitchStatus.WARNING]
        
        summary = f"Kill-Switches: {len(triggered)} triggered, {len(warnings)} warning\n"
        for ks in self.kill_switches:
            summary += f"  {ks.to_display_string()}\n"
        
        return summary
