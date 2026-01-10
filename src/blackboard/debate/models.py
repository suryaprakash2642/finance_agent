"""
Debate Models (debate.v1)

EPIC 4: Adversarial Loop (Debate, Termination, Consensus)
Story 4.1: Debate Orchestrator (State Machine)
Story 4.2: Termination Policy (A3)
Story 4.3: Convergence + Debate Quality Metrics
Story 4.4: Consensus Scoring (A2)
Story 4.5: Manual Review Packet (A1)

This module defines all models for the debate framework.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from ..constants import ConsensusState


# ============================================================================
# ENUMS
# ============================================================================

class DebateState(str, Enum):
    """
    State machine states for debate rounds.
    
    Story 4.1: Debate Orchestrator
    
    Flow: INITIALIZING → ANALYST_TURN → CRITIC_TURN → MEDIATOR_TURN → 
          (repeat or terminate to CONVERGED/STAGNATED/TERMINATED)
    """
    INITIALIZING = "initializing"
    ANALYST_TURN = "analyst_turn"
    CRITIC_TURN = "critic_turn"
    MEDIATOR_TURN = "mediator_turn"
    CONVERGED = "converged"
    STAGNATED = "stagnated"
    TERMINATED = "terminated"


class TerminationReason(str, Enum):
    """
    Why debate ended.
    
    Story 4.2: Termination Policy (A3)
    """
    MAX_ROUNDS_REACHED = "max_rounds"
    TIMEOUT = "timeout"
    CONVERGENCE_ACHIEVED = "convergence"
    STAGNATION_DETECTED = "stagnation"
    EARLY_CONSENSUS = "early_consensus"


class ManualReviewTriggerType(str, Enum):
    """
    Types of A1 manual review triggers.
    
    Story 4.5: Manual Review Packet Assembly
    
    From A1 specification:
    - GAP: Analyst vs Critic gap > 30 after max 3 rounds
    - EVIDENCE: Critical flag with < 2 unique sources
    - ANOMALY: Metric > 3σ from benchmark
    """
    GAP = "gap"
    EVIDENCE = "evidence"
    ANOMALY = "anomaly"


# ============================================================================
# CONFIGURATION MODELS
# ============================================================================

class TerminationPolicy(BaseModel):
    """
    Configuration for debate termination (A3).
    
    Story 4.2: Termination Policy Implementation
    
    A3 Locked Specification:
    - Max rounds = 3
    - Hard time cap = 30s
    - Early stop on convergence + confidence threshold
    - Stagnation when no meaningful delta
    
    Example:
        >>> policy = TerminationPolicy()
        >>> policy.max_rounds
        3
    """
    
    max_rounds: int = Field(
        default=3,
        ge=1,
        le=10,
        description="Maximum debate rounds (A3: locked to 3)"
    )
    
    timeout_seconds: float = Field(
        default=30.0,
        gt=0,
        description="Hard time cap in seconds (A3: locked to 30s)"
    )
    
    convergence_threshold: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Convergence score threshold for early stop"
    )
    
    min_confidence_threshold: float = Field(
        default=0.7,
        ge=0.0,
        le=1.0,
        description="Minimum confidence for convergence early stop"
    )
    
    stagnation_delta_threshold: float = Field(
        default=5.0,
        ge=0.0,
        description="Gap delta below which is considered stagnation"
    )


class ConsensusConfig(BaseModel):
    """
    Configuration for consensus scoring (A2).
    
    Story 4.4: Consensus Scoring Under Disagreement
    
    A2 Locked Specification:
    - CONSENSUS: Gap < 10
    - WEIGHTED: Gap 10-30
    - UNRESOLVED: Gap > 30 (triggers manual review)
    """
    
    consensus_gap_threshold: float = Field(
        default=10.0,
        ge=0.0,
        description="Max gap for CONSENSUS state"
    )
    
    weighted_gap_threshold: float = Field(
        default=30.0,
        ge=0.0,
        description="Max gap for WEIGHTED state (beyond = UNRESOLVED)"
    )
    
    unresolved_penalty: float = Field(
        default=5.0,
        ge=0.0,
        description="Score penalty when UNRESOLVED"
    )
    
    analyst_weight: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Analyst weight in WEIGHTED scoring (critic = 1 - this)"
    )


# ============================================================================
# ROUND AND METRICS MODELS
# ============================================================================

class DebateRound(BaseModel):
    """
    Single debate round data.
    
    Story 4.1: Debate Orchestrator
    Story 4.3: Convergence + Debate Quality Metrics
    """
    
    round_number: int = Field(
        ...,
        ge=1,
        description="Round number (1-indexed)"
    )
    
    analyst_score: Optional[float] = Field(
        None,
        ge=0.0,
        le=100.0,
        description="Analyst's proposed score"
    )
    
    analyst_confidence: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Analyst's confidence"
    )
    
    critic_score: Optional[float] = Field(
        None,
        ge=0.0,
        le=100.0,
        description="Critic's counter-score"
    )
    
    critic_confidence: Optional[float] = Field(
        None,
        ge=0.0,
        le=1.0,
        description="Critic's confidence"
    )
    
    gap: Optional[float] = Field(
        None,
        ge=0.0,
        description="abs(analyst_score - critic_score)"
    )
    
    convergence_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Convergence score for this round"
    )
    
    resolution_summary: str = Field(
        default="",
        description="Mediator's resolution summary"
    )
    
    started_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When round started"
    )
    
    ended_at: Optional[datetime] = Field(
        None,
        description="When round ended"
    )
    
    def calculate_gap(self) -> float:
        """Calculate gap between analyst and critic scores."""
        if self.analyst_score is not None and self.critic_score is not None:
            return abs(self.analyst_score - self.critic_score)
        return 0.0


class DebateMetrics(BaseModel):
    """
    Debate quality and convergence metrics.
    
    Story 4.3: Convergence + Debate Quality Metrics (+ trajectory)
    
    A3 Requirement: Store trajectory of gaps per round.
    """
    
    convergence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Final convergence score (0-1, higher = more agreement)"
    )
    
    debate_quality: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Quality score based on evidence density"
    )
    
    trajectory: List[float] = Field(
        ...,
        description="Gap values per round e.g. [45, 32, 30]"
    )
    
    total_rounds: int = Field(
        ...,
        ge=1,
        description="Total rounds completed"
    )
    
    avg_evidence_per_hypothesis: float = Field(
        default=0.0,
        ge=0.0,
        description="Average evidence refs per hypothesis"
    )
    
    attack_coverage: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Fraction of hypotheses attacked"
    )
    
    resolution_rate: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Fraction of attacks resolved"
    )


class DebateResult(BaseModel):
    """
    Complete result of a debate.
    
    Combines all stories' outputs.
    """
    
    run_id: str = Field(
        ...,
        description="Run identifier"
    )
    
    state: DebateState = Field(
        ...,
        description="Final debate state"
    )
    
    termination_reason: TerminationReason = Field(
        ...,
        description="Why debate ended"
    )
    
    rounds: List[DebateRound] = Field(
        ...,
        description="All debate rounds"
    )
    
    metrics: DebateMetrics = Field(
        ...,
        description="Convergence and quality metrics"
    )
    
    final_analyst_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Final analyst score"
    )
    
    final_critic_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Final critic score"
    )
    
    final_gap: float = Field(
        ...,
        ge=0.0,
        description="Final gap between analyst and critic"
    )
    
    consensus_state: ConsensusState = Field(
        ...,
        description="A2 consensus state"
    )
    
    composite_score: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="A2 composite score"
    )
    
    composite_confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Composite confidence"
    )
    
    manual_review_required: bool = Field(
        default=False,
        description="A1 trigger fired"
    )
    
    started_at: datetime = Field(
        ...,
        description="When debate started"
    )
    
    ended_at: datetime = Field(
        ...,
        description="When debate ended"
    )
    
    duration_seconds: float = Field(
        ...,
        ge=0.0,
        description="Total debate duration"
    )


# ============================================================================
# MANUAL REVIEW MODELS (A1)
# ============================================================================

class ManualReviewTrigger(BaseModel):
    """
    Record of an A1 manual review trigger.
    
    Story 4.5: Manual Review Packet Assembly
    """
    
    trigger_type: ManualReviewTriggerType = Field(
        ...,
        description="Type of trigger (gap/evidence/anomaly)"
    )
    
    triggered_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When trigger fired"
    )
    
    reason: str = Field(
        ...,
        description="Human-readable reason"
    )
    
    threshold: Optional[float] = Field(
        None,
        description="Threshold that was exceeded"
    )
    
    actual_value: Optional[float] = Field(
        None,
        description="Actual value that triggered"
    )
    
    evidence: Dict[str, Any] = Field(
        default_factory=dict,
        description="Supporting evidence/context"
    )


class ManualReviewPacket(BaseModel):
    """
    Complete A1 manual review packet.
    
    Story 4.5: Manual Review Packet Assembly
    
    Contains: what happened + why + evidence
    """
    
    run_id: str = Field(
        ...,
        description="Run identifier"
    )
    
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When packet was created"
    )
    
    triggers: List[ManualReviewTrigger] = Field(
        ...,
        min_length=1,
        description="All A1 triggers that fired"
    )
    
    what_happened: str = Field(
        ...,
        description="Executive summary of what happened"
    )
    
    why_triggered: str = Field(
        ...,
        description="Detailed explanation of why manual review needed"
    )
    
    evidence_summary: Dict[str, Any] = Field(
        default_factory=dict,
        description="Aggregated evidence from all triggers"
    )
    
    debate_summary: Optional[str] = Field(
        None,
        description="Summary of the debate progression"
    )
    
    recommendation: str = Field(
        ...,
        description="Recommended next steps for reviewer"
    )
    
    severity: Literal["low", "medium", "high", "critical"] = Field(
        default="medium",
        description="Severity level for prioritization"
    )
    
    @property
    def trigger_count(self) -> int:
        """Number of triggers in packet."""
        return len(self.triggers)
    
    @property
    def trigger_types(self) -> List[str]:
        """List of trigger type names."""
        return [t.trigger_type.value for t in self.triggers]
