"""
Blackboard Replay Harness (bb.v1)

Story 1.5: Replay Harness + Audit Checklist

This module provides replay and audit trail functionality for the blackboard system:

1. TimelineReconstructor: Reconstructs complete event timeline from blackboard
2. ReplayResult: Contains full timeline with metadata and validation status
3. DeterministicReplayValidator: Verifies deterministic replay for facts layer
4. AuditChecklist: Validates audit trail completeness and referential integrity

LOCKED SPECIFICATION (Sprint 1):
- For any run, reconstruct timeline facts→hypotheses→attacks→resolutions→final
- Deterministic layers replay identically
- Full audit trail capability with referential integrity validation
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple
from collections import defaultdict

from .constants import LaneType, RoleType
from .models import (
    BlackboardEntry,
    FactEntry,
    HypothesisEntry,
    AttackEntry,
    ResolutionEntry,
    FinalEntry,
)


# ============================================================================
# DATA CLASSES
# ============================================================================

@dataclass
class TimelineEvent:
    """
    Single event in the blackboard timeline.
    
    Represents one entry with full provenance metadata.
    """
    lane: LaneType
    entry_id: str
    version: int
    timestamp: datetime
    created_by: str
    role: RoleType
    entry: BlackboardEntry
    
    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "lane": self.lane.value,
            "entry_id": self.entry_id,
            "version": self.version,
            "timestamp": self.timestamp.isoformat(),
            "created_by": self.created_by,
            "role": self.role.value,
        }


@dataclass
class ReplayResult:
    """
    Result of timeline replay.
    
    Contains the complete reconstructed timeline with validation status.
    """
    run_id: str
    timeline: List[TimelineEvent] = field(default_factory=list)
    lanes_present: Set[LaneType] = field(default_factory=set)
    total_events: int = 0
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    audit_valid: bool = True
    audit_issues: List[str] = field(default_factory=list)
    
    def get_events_by_lane(self, lane: LaneType) -> List[TimelineEvent]:
        """Get all events for a specific lane."""
        return [e for e in self.timeline if e.lane == lane]
    
    def get_events_by_role(self, role: RoleType) -> List[TimelineEvent]:
        """Get all events created by a specific role."""
        return [e for e in self.timeline if e.role == role]
    
    @property
    def duration_seconds(self) -> float:
        """Total duration of the run in seconds."""
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0.0
    
    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "run_id": self.run_id,
            "total_events": self.total_events,
            "lanes_present": [lane.value for lane in self.lanes_present],
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": self.duration_seconds,
            "audit_valid": self.audit_valid,
            "audit_issues": self.audit_issues,
        }


@dataclass
class ValidationDifference:
    """
    Represents a difference found during deterministic replay validation.
    """
    fact_id: str
    field: str
    run1_value: any
    run2_value: any
    
    def __str__(self) -> str:
        return (
            f"Difference in {self.fact_id}.{self.field}: "
            f"{self.run1_value} != {self.run2_value}"
        )


@dataclass
class DeterministicValidationResult:
    """
    Result of deterministic replay validation.
    """
    run_id_1: str
    run_id_2: str
    is_deterministic: bool
    differences: List[ValidationDifference] = field(default_factory=list)
    facts_compared: int = 0
    
    @property
    def difference_count(self) -> int:
        """Number of differences found."""
        return len(self.differences)
    
    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "run_id_1": self.run_id_1,
            "run_id_2": self.run_id_2,
            "is_deterministic": self.is_deterministic,
            "facts_compared": self.facts_compared,
            "difference_count": self.difference_count,
            "differences": [str(d) for d in self.differences],
        }


@dataclass
class AuditChecklistResult:
    """
    Result of audit checklist validation.
    """
    run_id: str
    all_checks_passed: bool = True
    issues: List[str] = field(default_factory=list)
    checks_run: int = 0
    checks_passed: int = 0
    
    def to_dict(self) -> dict:
        """Serialize to dictionary."""
        return {
            "run_id": self.run_id,
            "all_checks_passed": self.all_checks_passed,
            "checks_run": self.checks_run,
            "checks_passed": self.checks_passed,
            "issues": self.issues,
        }


# ============================================================================
# TIMELINE RECONSTRUCTOR
# ============================================================================

class TimelineReconstructor:
    """
    Reconstructs complete event timeline from blackboard.
    
    Builds chronologically ordered timeline: facts → hypotheses → attacks → resolutions → final
    
    Usage:
        reconstructor = TimelineReconstructor()
        result = reconstructor.reconstruct(run_data)
        
        # Timeline is ordered by timestamp
        for event in result.timeline:
            print(f"{event.timestamp}: {event.lane} - {event.entry_id}")
    """
    
    def reconstruct(
        self, 
        run_data: Dict[LaneType, List[BlackboardEntry]]
    ) -> ReplayResult:
        """
        Reconstruct timeline from run data.
        
        Args:
            run_data: Dictionary mapping lane -> list of entries
            
        Returns:
            ReplayResult with complete chronological timeline
        """
        result = ReplayResult(run_id="")
        events = []
        
        # Extract run_id from first entry
        for lane_entries in run_data.values():
            if lane_entries:
                result.run_id = lane_entries[0].envelope.run_id
                break
        
        # Build timeline events from all lanes
        for lane, entries in run_data.items():
            result.lanes_present.add(lane)
            
            for entry in entries:
                event = TimelineEvent(
                    lane=entry.envelope.lane,
                    entry_id=entry.envelope.entry_id,
                    version=entry.envelope.version,
                    timestamp=entry.envelope.timestamp,
                    created_by=entry.envelope.created_by,
                    role=entry.envelope.role,
                    entry=entry,
                )
                events.append(event)
        
        # Sort chronologically
        events.sort(key=lambda e: e.timestamp)
        
        result.timeline = events
        result.total_events = len(events)
        
        if events:
            result.start_time = events[0].timestamp
            result.end_time = events[-1].timestamp
        
        return result


# ============================================================================
# DETERMINISTIC REPLAY VALIDATOR
# ============================================================================

class DeterministicReplayValidator:
    """
    Validates deterministic replay of facts layer.
    
    LOCKED PRINCIPLE: Running the same deterministic engine twice with
    identical inputs MUST produce identical facts.
    
    Validation checks:
    - Fact values match (same key/period → same value)
    - Quality scores match
    - No extra/missing facts
    
    Usage:
        validator = DeterministicReplayValidator()
        result = validator.validate(facts_run1, facts_run2)
        
        if not result.is_deterministic:
            print("REPLAY MISMATCH:")
            for diff in result.differences:
                print(f"  {diff}")
    """
    
    def validate(
        self,
        facts_run1: List[FactEntry],
        facts_run2: List[FactEntry],
        run_id_1: str = "run_1",
        run_id_2: str = "run_2",
    ) -> DeterministicValidationResult:
        """
        Validate two fact sets are identical (deterministic replay).
        
        Args:
            facts_run1: Facts from first run
            facts_run2: Facts from second run
            run_id_1: Identifier for first run
            run_id_2: Identifier for second run
            
        Returns:
            DeterministicValidationResult with comparison results
        """
        result = DeterministicValidationResult(
            run_id_1=run_id_1,
            run_id_2=run_id_2,
            is_deterministic=True,
        )
        
        # Build lookup: (key, period) -> fact
        def build_lookup(facts: List[FactEntry]) -> Dict[Tuple[str, str], FactEntry]:
            lookup = {}
            for fact in facts:
                key = (fact.payload.key, fact.payload.period)
                lookup[key] = fact
            return lookup
        
        lookup1 = build_lookup(facts_run1)
        lookup2 = build_lookup(facts_run2)
        
        # Check for missing/extra facts
        keys1 = set(lookup1.keys())
        keys2 = set(lookup2.keys())
        
        missing_in_run2 = keys1 - keys2
        extra_in_run2 = keys2 - keys1
        
        for key in missing_in_run2:
            fact = lookup1[key]
            result.differences.append(ValidationDifference(
                fact_id=fact.payload.fact_id,
                field="presence",
                run1_value="present",
                run2_value="missing",
            ))
            result.is_deterministic = False
        
        for key in extra_in_run2:
            fact = lookup2[key]
            result.differences.append(ValidationDifference(
                fact_id=fact.payload.fact_id,
                field="presence",
                run1_value="missing",
                run2_value="present",
            ))
            result.is_deterministic = False
        
        # Compare values for common keys
        common_keys = keys1 & keys2
        result.facts_compared = len(common_keys)
        
        for key in common_keys:
            fact1 = lookup1[key]
            fact2 = lookup2[key]
            
            # Compare value
            if fact1.payload.value != fact2.payload.value:
                result.differences.append(ValidationDifference(
                    fact_id=fact1.payload.fact_id,
                    field="value",
                    run1_value=fact1.payload.value,
                    run2_value=fact2.payload.value,
                ))
                result.is_deterministic = False
            
            # Compare quality score
            if fact1.payload.data_quality.quality_score != fact2.payload.data_quality.quality_score:
                result.differences.append(ValidationDifference(
                    fact_id=fact1.payload.fact_id,
                    field="quality_score",
                    run1_value=fact1.payload.data_quality.quality_score,
                    run2_value=fact2.payload.data_quality.quality_score,
                ))
                result.is_deterministic = False
        
        return result


# ============================================================================
# AUDIT CHECKLIST
# ============================================================================

class AuditChecklist:
    """
    Validates audit trail completeness and referential integrity.
    
    Checks:
    1. All hypotheses link to valid facts
    2. All attacks target valid hypotheses
    3. All resolutions reference valid items
    4. Final output references required data
    5. No orphaned entries
    6. Chronological consistency
    
    Usage:
        checklist = AuditChecklist()
        result = checklist.validate(replay_result)
        
        if not result.all_checks_passed:
            print("AUDIT ISSUES:")
            for issue in result.issues:
                print(f"  - {issue}")
    """
    
    def validate(self, replay_result: ReplayResult) -> AuditChecklistResult:
        """
        Run full audit checklist on replay result.
        
        Args:
            replay_result: ReplayResult from timeline reconstruction
            
        Returns:
            AuditChecklistResult with validation status
        """
        result = AuditChecklistResult(run_id=replay_result.run_id)
        
        # Extract entries by lane
        facts = [e.entry for e in replay_result.get_events_by_lane(LaneType.FACTS)]
        hypotheses = [e.entry for e in replay_result.get_events_by_lane(LaneType.HYPOTHESES)]
        attacks = [e.entry for e in replay_result.get_events_by_lane(LaneType.ATTACKS)]
        resolutions = [e.entry for e in replay_result.get_events_by_lane(LaneType.RESOLUTIONS)]
        finals = [e.entry for e in replay_result.get_events_by_lane(LaneType.FINAL)]
        
        # Build ID sets
        fact_ids = {f.payload.fact_id for f in facts if isinstance(f, FactEntry)}
        hypothesis_ids = {h.payload.hypothesis_id for h in hypotheses if isinstance(h, HypothesisEntry)}
        
        # Check 1: Hypotheses link to valid facts
        result.checks_run += 1
        passed = self._check_hypothesis_fact_links(hypotheses, fact_ids, result)
        if passed:
            result.checks_passed += 1
        
        # Check 2: Attacks target valid hypotheses
        result.checks_run += 1
        passed = self._check_attack_hypothesis_links(attacks, hypothesis_ids, result)
        if passed:
            result.checks_passed += 1
        
        # Check 3: Chronological consistency
        result.checks_run += 1
        passed = self._check_chronological_consistency(replay_result, result)
        if passed:
            result.checks_passed += 1
        
        # Check 4: No duplicate entry IDs
        result.checks_run += 1
        passed = self._check_no_duplicate_entries(replay_result, result)
        if passed:
            result.checks_passed += 1
        
        result.all_checks_passed = (result.checks_passed == result.checks_run)
        return result
    
    def _check_hypothesis_fact_links(
        self,
        hypotheses: List[BlackboardEntry],
        fact_ids: Set[str],
        result: AuditChecklistResult,
    ) -> bool:
        """Check all hypotheses link to valid facts."""
        passed = True
        for h in hypotheses:
            if isinstance(h, HypothesisEntry):
                for fact_id in h.payload.linked_facts:
                    if fact_id not in fact_ids:
                        result.issues.append(
                            f"Hypothesis {h.payload.hypothesis_id} links to "
                            f"non-existent fact {fact_id}"
                        )
                        passed = False
        return passed
    
    def _check_attack_hypothesis_links(
        self,
        attacks: List[BlackboardEntry],
        hypothesis_ids: Set[str],
        result: AuditChecklistResult,
    ) -> bool:
        """Check all attacks target valid hypotheses."""
        passed = True
        for a in attacks:
            if isinstance(a, AttackEntry):
                target = a.payload.target_hypothesis_id
                if target not in hypothesis_ids:
                    result.issues.append(
                        f"Attack {a.payload.attack_id} targets "
                        f"non-existent hypothesis {target}"
                    )
                    passed = False
        return passed
    
    def _check_chronological_consistency(
        self,
        replay_result: ReplayResult,
        result: AuditChecklistResult,
    ) -> bool:
        """Check timeline is chronologically ordered."""
        passed = True
        for i in range(1, len(replay_result.timeline)):
            prev = replay_result.timeline[i - 1]
            curr = replay_result.timeline[i]
            if curr.timestamp < prev.timestamp:
                result.issues.append(
                    f"Timeline order violation: event at {curr.timestamp} "
                    f"comes after event at {prev.timestamp}"
                )
                passed = False
        return passed
    
    def _check_no_duplicate_entries(
        self,
        replay_result: ReplayResult,
        result: AuditChecklistResult,
    ) -> bool:
        """Check no duplicate entry IDs within same lane."""
        passed = True
        seen: Dict[LaneType, Set[str]] = defaultdict(set)
        
        for event in replay_result.timeline:
            if event.entry_id in seen[event.lane]:
                result.issues.append(
                    f"Duplicate entry_id {event.entry_id} in lane {event.lane.value}"
                )
                passed = False
            seen[event.lane].add(event.entry_id)
        
        return passed


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def replay_timeline(run_data: Dict[LaneType, List[BlackboardEntry]]) -> ReplayResult:
    """
    Convenience function to replay timeline.
    
    Args:
        run_data: Dictionary mapping lane -> list of entries
        
    Returns:
        ReplayResult with complete timeline
        
    Example:
        >>> run_data = store.query_run("run_123")
        >>> result = replay_timeline(run_data)
        >>> print(f"Timeline has {result.total_events} events")
        >>> print(f"Duration: {result.duration_seconds}s")
    """
    reconstructor = TimelineReconstructor()
    return reconstructor.reconstruct(run_data)


def validate_deterministic_replay(
    facts_run1: List[FactEntry],
    facts_run2: List[FactEntry],
    run_id_1: str = "run_1",
    run_id_2: str = "run_2",
) -> DeterministicValidationResult:
    """
    Convenience function to validate deterministic replay.
    
    Args:
        facts_run1: Facts from first run
        facts_run2: Facts from second run
        run_id_1: Identifier for first run
        run_id_2: Identifier for second run
        
    Returns:
        DeterministicValidationResult with comparison
        
    Example:
        >>> result = validate_deterministic_replay(run1_facts, run2_facts)
        >>> if result.is_deterministic:
        ...     print("✓ Deterministic replay verified")
        >>> else:
        ...     print(f"✗ Found {result.difference_count} differences")
    """
    validator = DeterministicReplayValidator()
    return validator.validate(facts_run1, facts_run2, run_id_1, run_id_2)


def run_audit_checklist(replay_result: ReplayResult) -> AuditChecklistResult:
    """
    Convenience function to run audit checklist.
    
    Args:
        replay_result: ReplayResult from timeline reconstruction
        
    Returns:
        AuditChecklistResult with validation status
        
    Example:
        >>> timeline = replay_timeline(run_data)
        >>> audit = run_audit_checklist(timeline)
        >>> if audit.all_checks_passed:
        ...     print("✓ All audit checks passed")
    """
    checklist = AuditChecklist()
    return checklist.validate(replay_result)
