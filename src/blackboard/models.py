"""
Blackboard Pydantic Models (bb.v1)

LOCKED SPECIFICATION - Phase 0
Story 1.1: Schema Contracts Defined (Pydantic-ready)

This module defines the five lanes of the blackboard system:
- Facts: Deterministic truth surface
- Hypotheses: LLM claims with evidence
- Attacks: Critic contradictions
- Resolutions: Mediator decisions
- Final: Judge decision output

All schemas enforce:
- Global envelope (run_id, entry_id, versioning, provenance)
- Write ACL via role enums
- TTL/staleness support
- Immutability (append-only versioning)
"""

from datetime import datetime, timezone
from typing import Any, List, Optional, Union
from pydantic import BaseModel, Field, field_validator

from .constants import (
    LaneType,
    RoleType,
    ConsensusState,
    HypothesisStatus,
    SCHEMA_VERSION,
)


# ============================================================================
# GLOBAL ENVELOPE - Required for all lane entries
# ============================================================================

class BlackboardEnvelope(BaseModel):
    """
    Global envelope wrapping all blackboard entries.
    
    LOCKED SPECIFICATION:
    - Required for every write to any lane
    - Provides immutability, versioning, and provenance
    - Cannot be modified after write
    """
    
    # Execution grouping
    run_id: str = Field(
        ...,
        description="Groups all entries for one execution/analysis run"
    )
    
    # Unique identification
    entry_id: str = Field(
        ...,
        description="Unique ID for this specific blackboard record"
    )
    
    # Lane classification
    lane: LaneType = Field(
        ...,
        description="Which blackboard lane this entry belongs to"
    )
    
    # Versioning
    schema_version: str = Field(
        default=SCHEMA_VERSION,
        description="Blackboard schema version (locked: bb.v1)"
    )
    
    version: int = Field(
        ...,
        ge=1,
        description="Append-only version number (1-indexed, increments on updates)"
    )
    
    # Provenance
    timestamp: datetime = Field(
        ...,
        description="Write timestamp (immutable)"
    )
    
    created_by: str = Field(
        ...,
        description="Service/agent identifier that created this entry"
    )
    
    role: RoleType = Field(
        ...,
        description="Role of the creator (for ACL enforcement)"
    )
    
    @field_validator('timestamp')
    @classmethod
    def validate_timestamp_tz_aware(cls, v: datetime) -> datetime:
        """
        Enforce timezone-aware timestamps normalized to UTC.
        
        Prevents replay drift across server regions and ensures
        consistent timestamp comparison across distributed systems.
        
        Raises:
            ValueError: If timestamp is timezone-naive
        """
        if v.tzinfo is None or v.utcoffset() is None:
            raise ValueError(
                "timestamp must be timezone-aware. "
                "Use datetime.now(timezone.utc) instead of datetime.now()"
            )
        # Normalize to UTC for storage
        return v.astimezone(timezone.utc)
    
    model_config = {"frozen": True}  # Immutable after creation


# ============================================================================
# DATA QUALITY - Nested model for Facts
# ============================================================================

class DataQuality(BaseModel):
    """
    Data quality metadata for Facts.
    Supports staleness detection and quality scoring.
    """
    
    quality_score: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Quality confidence score (0.0-1.0)"
    )
    
    is_stale: bool = Field(
        default=False,
        description="Whether this fact is stale/expired"
    )
    
    staleness_flags: List[str] = Field(
        default_factory=list,
        description="Specific staleness warnings (e.g., 'benchmark_outdated')"
    )
    
    missingness_pct: Optional[float] = Field(
        None,
        ge=0.0,
        le=100.0,
        description="Percentage of missing data points"
    )
    
    anomaly_detected: bool = Field(
        default=False,
        description="Whether anomalies were detected in this data"
    )


# ============================================================================
# LANE SCHEMAS - Five Locked Lanes
# ============================================================================

class FactPayload(BaseModel):
    """
    Facts lane - Deterministic truth surface only
    
    LOCKED ACL: writable only by deterministic_engine
    LOCKED RULE: immutable once written; updates create new versions
    """
    
    fact_id: str = Field(
        ...,
        description="Unique identifier for this fact"
    )
    
    key: str = Field(
        ...,
        description="Fact key/name (e.g., 'debt_to_equity', 'revenue_cagr')"
    )
    
    value: Any = Field(
        ...,
        description="Fact value (can be numeric, string, or structured)"
    )
    
    unit: Optional[str] = Field(
        None,
        description="Unit of measurement (e.g., 'USD', 'percent', 'ratio')"
    )
    
    period: str = Field(
        ...,
        description="Time period for this fact (e.g., 'FY2023', 'Q1-2024')"
    )
    
    source_engine: str = Field(
        ...,
        description="Name of the deterministic engine that produced this fact"
    )
    
    data_quality: DataQuality = Field(
        ...,
        description="Quality and staleness metadata"
    )


class HypothesisPayload(BaseModel):
    """
    Hypotheses lane - LLM claims tethered to evidence
    
    LOCKED ACL: writable only by analyst_agent
    LOCKED RULE: must reference existing fact_ids (referential integrity)
    """
    
    hypothesis_id: str = Field(
        ...,
        description="Unique identifier for this hypothesis"
    )
    
    agent_id: str = Field(
        ...,
        description="ID of the analyst agent that created this hypothesis"
    )
    
    claim: str = Field(
        ...,
        description="The hypothesis claim/statement"
    )
    
    linked_facts: List[str] = Field(
        ...,
        description="List of fact_ids that support this hypothesis (referential integrity)"
    )
    
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score for this hypothesis (0.0-1.0)"
    )
    
    evidence_refs: List[str] = Field(
        ...,
        description="References to evidence sources/documents"
    )
    
    ttl_rounds: int = Field(
        ...,
        ge=1,
        description="Time-to-live in debate rounds"
    )
    
    status: HypothesisStatus = Field(
        default=HypothesisStatus.ACTIVE,
        description="Current status of this hypothesis"
    )
    
    @field_validator('linked_facts')
    @classmethod
    def validate_linked_facts_not_empty(cls, v):
        if not v:
            raise ValueError("Hypotheses must link to at least one fact")
        return v


class AttackPayload(BaseModel):
    """
    Attacks lane - Critic contradictions to hypotheses
    
    LOCKED ACL: writable only by critic_agent
    LOCKED RULE: must reference existing hypothesis_id (referential integrity)
    """
    
    attack_id: str = Field(
        ...,
        description="Unique identifier for this attack"
    )
    
    critic_id: str = Field(
        ...,
        description="ID of the critic agent that created this attack"
    )
    
    target_hypothesis_id: str = Field(
        ...,
        description="ID of the hypothesis being attacked (referential integrity)"
    )
    
    contradiction_type: str = Field(
        ...,
        description="Type of contradiction (e.g., 'evidence_mismatch', 'logic_flaw')"
    )
    
    severity: str = Field(
        ...,
        description="Severity level (e.g., 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL')"
    )
    
    evidence_refs: List[str] = Field(
        ...,
        description="Evidence supporting this attack"
    )
    
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence in this attack (0.0-1.0)"
    )


class ResolutionPayload(BaseModel):
    """
    Resolutions lane - Mediator decisions
    
    LOCKED ACL: writable only by mediator
    LOCKED RULE: immutable; re-openings create new versioned entries
    """
    
    resolution_id: str = Field(
        ...,
        description="Unique identifier for this resolution"
    )
    
    resolved_items: List[str] = Field(
        default_factory=list,
        description="List of item IDs that were resolved"
    )
    
    unresolved_items: List[str] = Field(
        default_factory=list,
        description="List of item IDs that remain unresolved"
    )
    
    rationale: str = Field(
        ...,
        description="Explanation of the resolution decision"
    )
    
    convergence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Degree of consensus achieved (0.0-1.0)"
    )
    
    debate_quality: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Quality of the debate process (0.0-1.0)"
    )


class OverrideRecord(BaseModel):
    """Record of a correlation rule override applied to the score"""
    
    rule_id: str = Field(
        ...,
        description="ID of the correlation rule that triggered"
    )
    
    trigger_facts: List[str] = Field(
        ...,
        description="Fact IDs that triggered this override"
    )
    
    impact: str = Field(
        ...,
        description="Description of impact (e.g., 'capped score to 40')"
    )
    
    evidence_refs: List[str] = Field(
        default_factory=list,
        description="Evidence supporting this override"
    )


class FinalPayload(BaseModel):
    """
    Final lane - Judge decision output
    
    LOCKED ACL: writable only by judge
    LOCKED OUTPUT CONTRACT (A2): required fields for every run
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
    
    # Judge narrative outputs
    thesis: str = Field(
        ...,
        description="Bull case / positive thesis"
    )
    
    anti_thesis: str = Field(
        ...,
        description="Bear case / negative thesis"
    )
    
    spof: str = Field(
        ...,
        description="Single point of failure analysis"
    )
    
    kill_switches: List[str] = Field(
        ...,
        description="Kill-switch monitoring indicators"
    )
    
    # Forensic trace
    overrides_applied: List[OverrideRecord] = Field(
        default_factory=list,
        description="List of correlation rule overrides applied"
    )


# ============================================================================
# FULL BLACKBOARD ENTRY - Envelope + Payload
# ============================================================================

class FactEntry(BaseModel):
    """Complete Fact entry: envelope + payload"""
    envelope: BlackboardEnvelope
    payload: FactPayload


class HypothesisEntry(BaseModel):
    """Complete Hypothesis entry: envelope + payload"""
    envelope: BlackboardEnvelope
    payload: HypothesisPayload


class AttackEntry(BaseModel):
    """Complete Attack entry: envelope + payload"""
    envelope: BlackboardEnvelope
    payload: AttackPayload


class ResolutionEntry(BaseModel):
    """Complete Resolution entry: envelope + payload"""
    envelope: BlackboardEnvelope
    payload: ResolutionPayload


class FinalEntry(BaseModel):
    """Complete Final entry: envelope + payload"""
    envelope: BlackboardEnvelope
    payload: FinalPayload


# ============================================================================
# UNION TYPE - For type-safe operations
# ============================================================================

BlackboardEntry = Union[
    FactEntry,
    HypothesisEntry,
    AttackEntry,
    ResolutionEntry,
    FinalEntry,
]
"""Union type for any blackboard entry - enables type-safe pattern matching"""
