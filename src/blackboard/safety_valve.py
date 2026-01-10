"""
Safety Valve Module (bb.v1)

Story 1.4: TTL/Staleness Policy - Safety Valve Implementation

This module implements the safety valve mechanism that triggers
manual review when critical staleness conditions are detected.

LOCKED SPECIFICATION (Phase 0):
- If benchmark data is stale for required benchmark-dependent 
  computations, set manual_review_required = true in Final output

Safety valve conditions:
1. Stale benchmark data detected
2. Critical facts with data quality issues
3. High percentage of expired hypotheses
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from .staleness import StalenessReport, ExpirationReason


class SafetyValveTrigger(str, Enum):
    """Types of safety valve triggers."""
    STALE_BENCHMARK = "stale_benchmark"
    LOW_QUALITY_CRITICAL_FACT = "low_quality_critical_fact"
    HIGH_EXPIRATION_RATE = "high_expiration_rate"
    ANOMALY_IN_CRITICAL_METRIC = "anomaly_in_critical_metric"


@dataclass(frozen=True)
class SafetyValveTriggerEvent:
    """
    Record of a safety valve trigger event.
    
    Immutable record for audit trail.
    """
    trigger_type: SafetyValveTrigger
    entry_id: str
    reason: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "trigger_type": self.trigger_type.value,
            "entry_id": self.entry_id,
            "reason": self.reason,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class SafetyValveResult:
    """
    Result of safety valve evaluation.
    
    Contains the manual_review_required flag and all trigger
    events that contributed to the decision.
    """
    run_id: str
    manual_review_required: bool = False
    trigger_events: List[SafetyValveTriggerEvent] = field(default_factory=list)
    evaluated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    
    def add_trigger(self, event: SafetyValveTriggerEvent) -> None:
        """Add a trigger event (automatically sets manual_review_required=True)."""
        self.trigger_events.append(event)
        self.manual_review_required = True
    
    @property
    def trigger_count(self) -> int:
        """Number of safety valve triggers."""
        return len(self.trigger_events)
    
    @property
    def trigger_types(self) -> List[str]:
        """List of trigger type names."""
        return [t.trigger_type.value for t in self.trigger_events]
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "run_id": self.run_id,
            "manual_review_required": self.manual_review_required,
            "trigger_count": self.trigger_count,
            "trigger_types": self.trigger_types,
            "trigger_events": [t.to_dict() for t in self.trigger_events],
            "evaluated_at": self.evaluated_at.isoformat(),
        }


class SafetyValveEvaluator:
    """
    Evaluates staleness report and determines if safety valve should trigger.
    
    LOCKED BEHAVIOR:
    - Stale benchmark → always triggers manual review
    - Anomalies in critical metrics → triggers manual review
    - High expiration rate (>50% hypotheses expired) → triggers manual review
    
    Usage:
        evaluator = SafetyValveEvaluator()
        result = evaluator.evaluate(staleness_report)
        if result.manual_review_required:
            print("Safety valve triggered:", result.trigger_types)
    """
    
    def __init__(
        self,
        expiration_rate_threshold: float = 0.5,
        critical_fact_keys: Optional[List[str]] = None,
    ):
        """
        Initialize safety valve evaluator.
        
        Args:
            expiration_rate_threshold: Fraction of expired hypotheses that
                triggers safety valve (0.0-1.0)
            critical_fact_keys: List of fact keys that are critical - any
                staleness in these triggers safety valve
        """
        self._expiration_threshold = expiration_rate_threshold
        self._critical_keys = set(critical_fact_keys or [])
    
    def evaluate(self, report: StalenessReport) -> SafetyValveResult:
        """
        Evaluate staleness report and determine safety valve status.
        
        Args:
            report: StalenessReport from staleness evaluation
            
        Returns:
            SafetyValveResult with triggers and manual_review_required flag
        """
        result = SafetyValveResult(run_id=report.run_id)
        
        # Check 1: Stale benchmarks → always trigger
        for stale in report.stale_benchmarks:
            result.add_trigger(SafetyValveTriggerEvent(
                trigger_type=SafetyValveTrigger.STALE_BENCHMARK,
                entry_id=stale.entry_id,
                reason=f"Stale benchmark: {stale.details}",
            ))
        
        # Check 2: Anomalies in facts
        for stale in report.stale_facts:
            if stale.reason == ExpirationReason.ANOMALY_DETECTED:
                result.add_trigger(SafetyValveTriggerEvent(
                    trigger_type=SafetyValveTrigger.ANOMALY_IN_CRITICAL_METRIC,
                    entry_id=stale.entry_id,
                    reason=f"Anomaly detected: {stale.details}",
                ))
        
        # Check 3: High hypothesis expiration rate
        total_hypotheses = len(report.expired_hypotheses) + len(report.active_hypotheses)
        if total_hypotheses > 0:
            expiration_rate = len(report.expired_hypotheses) / total_hypotheses
            if expiration_rate > self._expiration_threshold:
                result.add_trigger(SafetyValveTriggerEvent(
                    trigger_type=SafetyValveTrigger.HIGH_EXPIRATION_RATE,
                    entry_id="aggregate",
                    reason=(
                        f"High expiration rate: {expiration_rate:.1%} of hypotheses "
                        f"expired ({len(report.expired_hypotheses)}/{total_hypotheses})"
                    ),
                ))
        
        # Propagate any triggers already in the report
        if report.manual_review_required and not result.manual_review_required:
            for reason in report.manual_review_reasons:
                result.add_trigger(SafetyValveTriggerEvent(
                    trigger_type=SafetyValveTrigger.STALE_BENCHMARK,
                    entry_id="from_report",
                    reason=reason,
                ))
        
        return result


def check_safety_valve(report: StalenessReport) -> SafetyValveResult:
    """
    Convenience function to check safety valve status.
    
    Args:
        report: StalenessReport from staleness evaluation
        
    Returns:
        SafetyValveResult with manual_review_required flag
        
    Example:
        >>> result = check_safety_valve(staleness_report)
        >>> if result.manual_review_required:
        ...     print("ALERT: Manual review required")
        ...     for trigger in result.trigger_events:
        ...         print(f"  - {trigger.trigger_type}: {trigger.reason}")
    """
    evaluator = SafetyValveEvaluator()
    return evaluator.evaluate(report)
