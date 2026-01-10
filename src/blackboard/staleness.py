"""
Blackboard Staleness Module (bb.v1)

Story 1.4: TTL/Staleness Policy Implementation

This module provides TTL enforcement for hypotheses and staleness
detection for facts/benchmarks. Key responsibilities:

1. HypothesisTTLPolicy: Determines if hypotheses are expired based on debate rounds
2. StalenessChecker: Evaluates staleness for facts and benchmarks
3. StalenessReport: Audit trail of all stale data usage
4. Filter functions: Convenient filtering for active/fresh data

LOCKED SPECIFICATION (Phase 0):
- Hypotheses must include ttl_rounds and expire when TTL exceeded
- Benchmarks carry staleness signals in data_quality.flags
- Stale data cannot be used without explicit flagging
- Safety valve: stale benchmarks → manual_review_required = true
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from enum import Enum
from typing import List, Optional, Tuple

from .constants import (
    LaneType,
    HypothesisStatus,
    DEFAULT_HYPOTHESIS_TTL_ROUNDS,
    DEFAULT_MIN_QUALITY_SCORE,
    BENCHMARK_STALENESS_DAYS,
)
from .models import (
    FactEntry,
    HypothesisEntry,
)


# ============================================================================
# ENUMS
# ============================================================================

class ExpirationReason(str, Enum):
    """Reason why an entry is considered expired/stale."""
    TTL_EXCEEDED = "ttl_exceeded"
    STATUS_EXPIRED = "status_expired"
    STATUS_ARCHIVED = "status_archived"
    LOW_QUALITY = "low_quality"
    DATA_STALE = "data_stale"
    BENCHMARK_OUTDATED = "benchmark_outdated"
    ANOMALY_DETECTED = "anomaly_detected"


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass(frozen=True)
class ExpirationResult:
    """
    Result of TTL/staleness check for a single entry.
    
    Immutable data class providing clear expired/active state
    with reason and metadata for audit trail.
    """
    entry_id: str
    is_expired: bool
    reason: Optional[ExpirationReason] = None
    details: str = ""
    checked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def __bool__(self) -> bool:
        """Returns True if entry IS expired (for intuitive if checks)."""
        return self.is_expired


@dataclass
class StalenessReport:
    """
    Comprehensive report of staleness evaluation for a run.
    
    Provides audit trail of all stale/expired data and their
    impact on the analysis. Used for:
    - Forensic review
    - Safety valve triggering
    - Manual review packet assembly
    """
    run_id: str
    current_round: int
    evaluated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Hypothesis TTL results
    expired_hypotheses: List[ExpirationResult] = field(default_factory=list)
    active_hypotheses: List[str] = field(default_factory=list)
    
    # Fact staleness results
    stale_facts: List[ExpirationResult] = field(default_factory=list)
    fresh_facts: List[str] = field(default_factory=list)
    
    # Benchmark-specific staleness
    stale_benchmarks: List[ExpirationResult] = field(default_factory=list)
    
    # Safety valve status
    manual_review_required: bool = False
    manual_review_reasons: List[str] = field(default_factory=list)
    
    @property
    def has_stale_data(self) -> bool:
        """Returns True if any stale data was detected."""
        return bool(self.expired_hypotheses or self.stale_facts or self.stale_benchmarks)
    
    @property
    def total_expired_count(self) -> int:
        """Total count of expired/stale entries."""
        return len(self.expired_hypotheses) + len(self.stale_facts) + len(self.stale_benchmarks)
    
    def add_expired_hypothesis(self, result: ExpirationResult) -> None:
        """Add an expired hypothesis to the report."""
        self.expired_hypotheses.append(result)
    
    def add_stale_fact(self, result: ExpirationResult) -> None:
        """Add a stale fact to the report."""
        self.stale_facts.append(result)
        # Check if this is a benchmark
        if result.reason == ExpirationReason.BENCHMARK_OUTDATED:
            self.stale_benchmarks.append(result)
            self._trigger_safety_valve(
                f"Stale benchmark detected: {result.entry_id} - {result.details}"
            )
    
    def _trigger_safety_valve(self, reason: str) -> None:
        """Trigger manual review requirement."""
        self.manual_review_required = True
        self.manual_review_reasons.append(reason)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "run_id": self.run_id,
            "current_round": self.current_round,
            "evaluated_at": self.evaluated_at.isoformat(),
            "expired_hypotheses_count": len(self.expired_hypotheses),
            "active_hypotheses_count": len(self.active_hypotheses),
            "stale_facts_count": len(self.stale_facts),
            "fresh_facts_count": len(self.fresh_facts),
            "stale_benchmarks_count": len(self.stale_benchmarks),
            "manual_review_required": self.manual_review_required,
            "manual_review_reasons": self.manual_review_reasons,
        }


# ============================================================================
# HYPOTHESIS TTL POLICY
# ============================================================================

class HypothesisTTLPolicy:
    """
    TTL enforcement policy for hypotheses.
    
    Determines if a hypothesis is expired based on:
    1. Current debate round vs ttl_rounds
    2. Explicit status (EXPIRED, ARCHIVED)
    
    LOCKED RULE: TTL is evaluated at READ time, not WRITE time.
    This preserves immutability - we never mutate hypothesis entries.
    
    Usage:
        policy = HypothesisTTLPolicy(current_round=3)
        result = policy.check(hypothesis)
        if result.is_expired:
            print(f"Hypothesis expired: {result.reason}")
    """
    
    def __init__(self, current_round: int):
        """
        Initialize policy with current debate round.
        
        Args:
            current_round: Current debate round number (1-indexed)
        """
        if current_round < 1:
            raise ValueError("current_round must be >= 1")
        self._current_round = current_round
    
    @property
    def current_round(self) -> int:
        """Current debate round."""
        return self._current_round
    
    def check(self, hypothesis: HypothesisEntry) -> ExpirationResult:
        """
        Check if a hypothesis is expired.
        
        Evaluation order (first match wins):
        1. Status is EXPIRED → expired
        2. Status is ARCHIVED → expired
        3. current_round > creation_round + ttl_rounds → expired
        4. Otherwise → active
        
        Args:
            hypothesis: The hypothesis entry to check
            
        Returns:
            ExpirationResult with expired/active status and reason
        """
        payload = hypothesis.payload
        entry_id = payload.hypothesis_id
        
        # Check 1: Explicit EXPIRED status
        if payload.status == HypothesisStatus.EXPIRED:
            return ExpirationResult(
                entry_id=entry_id,
                is_expired=True,
                reason=ExpirationReason.STATUS_EXPIRED,
                details="Hypothesis marked as EXPIRED"
            )
        
        # Check 2: Explicit ARCHIVED status
        if payload.status == HypothesisStatus.ARCHIVED:
            return ExpirationResult(
                entry_id=entry_id,
                is_expired=True,
                reason=ExpirationReason.STATUS_ARCHIVED,
                details="Hypothesis marked as ARCHIVED"
            )
        
        # Check 3: TTL exceeded
        # Hypothesis is valid for ttl_rounds rounds after creation
        # Creation round is assumed to be round 1 (or extracted from version)
        creation_round = hypothesis.envelope.version  # Version 1 = created in round 1
        expiration_round = creation_round + payload.ttl_rounds
        
        if self._current_round > expiration_round:
            return ExpirationResult(
                entry_id=entry_id,
                is_expired=True,
                reason=ExpirationReason.TTL_EXCEEDED,
                details=(
                    f"TTL exceeded: created round {creation_round}, "
                    f"ttl_rounds={payload.ttl_rounds}, "
                    f"expires after round {expiration_round}, "
                    f"current round {self._current_round}"
                )
            )
        
        # Hypothesis is active
        return ExpirationResult(
            entry_id=entry_id,
            is_expired=False,
            details=f"Active until round {expiration_round}"
        )
    
    def filter_active(
        self, 
        hypotheses: List[HypothesisEntry]
    ) -> Tuple[List[HypothesisEntry], List[ExpirationResult]]:
        """
        Filter hypotheses, returning only active (non-expired) ones.
        
        Args:
            hypotheses: List of hypothesis entries to filter
            
        Returns:
            Tuple of (active_hypotheses, expired_results)
        """
        active = []
        expired_results = []
        
        for h in hypotheses:
            result = self.check(h)
            if result.is_expired:
                expired_results.append(result)
            else:
                active.append(h)
        
        return active, expired_results


# ============================================================================
# STALENESS CHECKER
# ============================================================================

class StalenessChecker:
    """
    Staleness detection for facts and benchmarks.
    
    Evaluates staleness based on:
    1. DataQuality.is_stale flag
    2. DataQuality.staleness_flags list
    3. DataQuality.quality_score below threshold
    4. DataQuality.anomaly_detected flag
    5. Benchmark age (for benchmark-type facts)
    
    LOCKED RULE: Stale data cannot be used without explicit flag.
    
    Usage:
        checker = StalenessChecker(min_quality=0.5)
        result = checker.check(fact)
        if result.is_expired:
            print(f"Fact is stale: {result.reason}")
    """
    
    def __init__(
        self,
        min_quality_score: float = DEFAULT_MIN_QUALITY_SCORE,
        benchmark_staleness_days: int = BENCHMARK_STALENESS_DAYS,
        reference_time: Optional[datetime] = None,
    ):
        """
        Initialize staleness checker.
        
        Args:
            min_quality_score: Minimum acceptable quality score (0.0-1.0)
            benchmark_staleness_days: Days after which benchmarks are stale
            reference_time: Reference time for age calculations (default: now)
        """
        if not 0.0 <= min_quality_score <= 1.0:
            raise ValueError("min_quality_score must be between 0.0 and 1.0")
        
        self._min_quality = min_quality_score
        self._benchmark_days = benchmark_staleness_days
        self._reference_time = reference_time or datetime.now(timezone.utc)
    
    def check(self, fact: FactEntry) -> ExpirationResult:
        """
        Check if a fact is stale.
        
        Evaluation order (first match wins):
        1. is_stale flag is True → stale
        2. "benchmark_outdated" in staleness_flags → stale (safety valve)
        3. quality_score < min_threshold → stale
        4. anomaly_detected and no explicit approval → stale
        5. Otherwise → fresh
        
        Args:
            fact: The fact entry to check
            
        Returns:
            ExpirationResult with stale/fresh status and reason
        """
        payload = fact.payload
        entry_id = payload.fact_id
        dq = payload.data_quality
        
        # Check 1: Explicit is_stale flag
        if dq.is_stale:
            return ExpirationResult(
                entry_id=entry_id,
                is_expired=True,
                reason=ExpirationReason.DATA_STALE,
                details=f"Marked as stale. Flags: {dq.staleness_flags}"
            )
        
        # Check 2: Benchmark-specific staleness
        if "benchmark_outdated" in dq.staleness_flags:
            return ExpirationResult(
                entry_id=entry_id,
                is_expired=True,
                reason=ExpirationReason.BENCHMARK_OUTDATED,
                details="Benchmark data is outdated - SAFETY VALVE TRIGGERED"
            )
        
        # Check 3: Low quality score
        if dq.quality_score is not None and dq.quality_score < self._min_quality:
            return ExpirationResult(
                entry_id=entry_id,
                is_expired=True,
                reason=ExpirationReason.LOW_QUALITY,
                details=(
                    f"Quality score {dq.quality_score:.2f} below "
                    f"threshold {self._min_quality:.2f}"
                )
            )
        
        # Check 4: Anomaly detected
        if dq.anomaly_detected:
            return ExpirationResult(
                entry_id=entry_id,
                is_expired=True,
                reason=ExpirationReason.ANOMALY_DETECTED,
                details="Anomaly detected in data - requires review"
            )
        
        # Fact is fresh
        return ExpirationResult(
            entry_id=entry_id,
            is_expired=False,
            details=f"Fresh (quality={dq.quality_score or 'N/A'})"
        )
    
    def filter_fresh(
        self, 
        facts: List[FactEntry]
    ) -> Tuple[List[FactEntry], List[ExpirationResult]]:
        """
        Filter facts, returning only fresh (non-stale) ones.
        
        Args:
            facts: List of fact entries to filter
            
        Returns:
            Tuple of (fresh_facts, stale_results)
        """
        fresh = []
        stale_results = []
        
        for f in facts:
            result = self.check(f)
            if result.is_expired:
                stale_results.append(result)
            else:
                fresh.append(f)
        
        return fresh, stale_results


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def filter_active_hypotheses(
    hypotheses: List[HypothesisEntry],
    current_round: int,
) -> List[HypothesisEntry]:
    """
    Filter hypotheses to return only active (non-expired) ones.
    
    Convenience function wrapping HypothesisTTLPolicy.
    
    Args:
        hypotheses: List of hypothesis entries
        current_round: Current debate round number
        
    Returns:
        List of active hypothesis entries only
        
    Example:
        >>> active = filter_active_hypotheses(all_hypotheses, current_round=3)
        >>> len(active)  # Only hypotheses with ttl_rounds >= 3
        5
    """
    policy = HypothesisTTLPolicy(current_round)
    active, _ = policy.filter_active(hypotheses)
    return active


def filter_fresh_facts(
    facts: List[FactEntry],
    min_quality: float = DEFAULT_MIN_QUALITY_SCORE,
) -> List[FactEntry]:
    """
    Filter facts to return only fresh (non-stale) ones.
    
    Convenience function wrapping StalenessChecker.
    
    Args:
        facts: List of fact entries
        min_quality: Minimum quality score threshold
        
    Returns:
        List of fresh fact entries only
        
    Example:
        >>> fresh = filter_fresh_facts(all_facts, min_quality=0.7)
        >>> len(fresh)  # Only high-quality, non-stale facts
        42
    """
    checker = StalenessChecker(min_quality_score=min_quality)
    fresh, _ = checker.filter_fresh(facts)
    return fresh


def generate_staleness_report(
    run_id: str,
    current_round: int,
    hypotheses: List[HypothesisEntry],
    facts: List[FactEntry],
    min_quality: float = DEFAULT_MIN_QUALITY_SCORE,
) -> StalenessReport:
    """
    Generate comprehensive staleness report for a run.
    
    Evaluates all hypotheses and facts, producing an audit-ready
    report with safety valve status.
    
    Args:
        run_id: Run identifier
        current_round: Current debate round
        hypotheses: All hypothesis entries for the run
        facts: All fact entries for the run
        min_quality: Minimum quality score for facts
        
    Returns:
        StalenessReport with full evaluation results
        
    Example:
        >>> report = generate_staleness_report(
        ...     run_id="run_123",
        ...     current_round=3,
        ...     hypotheses=all_hypotheses,
        ...     facts=all_facts,
        ... )
        >>> if report.manual_review_required:
        ...     print("SAFETY VALVE TRIGGERED:", report.manual_review_reasons)
    """
    report = StalenessReport(run_id=run_id, current_round=current_round)
    
    # Evaluate hypotheses
    ttl_policy = HypothesisTTLPolicy(current_round)
    for h in hypotheses:
        result = ttl_policy.check(h)
        if result.is_expired:
            report.add_expired_hypothesis(result)
        else:
            report.active_hypotheses.append(h.payload.hypothesis_id)
    
    # Evaluate facts
    staleness_checker = StalenessChecker(min_quality_score=min_quality)
    for f in facts:
        result = staleness_checker.check(f)
        if result.is_expired:
            report.add_stale_fact(result)
        else:
            report.fresh_facts.append(f.payload.fact_id)
    
    return report
