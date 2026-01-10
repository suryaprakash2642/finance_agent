"""
Blackboard Event Store (bb.v1)

Append-only event log with versioning and provenance tracking.
Story 1.2: Event Store + Versioning + Provenance

Key features:
- Append-only semantics (no deletes, no in-place updates)
- Automatic version validation (sequential: 1, 2, 3...)
- Full provenance tracking via envelope metadata
- ACL enforcement integration
- Query interface for retrieval
"""

from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import datetime
from threading import RLock
from typing import Dict, List, Optional

from .constants import LaneType
from .models import BlackboardEntry
from .validation import validate_envelope
from .exceptions import VersioningError


def get_object_id(entry: BlackboardEntry) -> str:
    """
    Extract logical object ID from entry payload.
    
    This provides semantic object identity based on the entry type:
    - Facts: fact_id
    - Hypotheses: hypothesis_id
    - Attacks: attack_id
    - Resolutions: resolution_id
    - Final: run_id (allows multiple final revisions per run)
    
    Args:
        entry: The blackboard entry
        
    Returns:
        Logical object identifier string
        
    Raises:
        TypeError: If entry type is unknown
    """
    # Import here to avoid circular dependency
    from .models import (
        FactEntry, HypothesisEntry, AttackEntry,
        ResolutionEntry, FinalEntry
    )
    
    if isinstance(entry, FactEntry):
        return entry.payload.fact_id
    elif isinstance(entry, HypothesisEntry):
        return entry.payload.hypothesis_id
    elif isinstance(entry, AttackEntry):
        return entry.payload.attack_id
    elif isinstance(entry, ResolutionEntry):
        return entry.payload.resolution_id
    elif isinstance(entry, FinalEntry):
        # Final uses run_id as object ID (allows versioned final decisions)
        return entry.envelope.run_id
    else:
        raise TypeError(f"Unknown entry type: {type(entry)}")


class EventStore(ABC):
    """
    Abstract event store interface.
    
    Defines the contract for append-only event storage with versioning.
    Implementations can be in-memory, file-based, or database-backed.
    """
    
    @abstractmethod
    def append(self, entry: BlackboardEntry) -> None:
        """
        Append an entry to the event log.
        
        Rules:
        - First version must be 1
        - Subsequent versions must be sequential (no gaps)
        - ACL rules enforced (if enabled)
        - Entry is immutable after append
        
        Args:
            entry: The blackboard entry to append
            
        Raises:
            ACLViolation: If role cannot write to lane
            VersioningError: If version is not sequential
        """
        pass
    
    @abstractmethod
    def get_latest(self, run_id: str, entry_id: str) -> Optional[BlackboardEntry]:
        """
        Get the latest version of an entry.
        
        Args:
            run_id: Run identifier
            entry_id: Entry identifier
            
        Returns:
            Latest version of entry, or None if not found
        """
        pass
    
    @abstractmethod
    def get_version(
        self, 
        run_id: str, 
        entry_id: str, 
        version: int
    ) -> Optional[BlackboardEntry]:
        """
        Get a specific version of an entry.
        
        Args:
            run_id: Run identifier
            entry_id: Entry identifier
            version: Version number (1-indexed)
            
        Returns:
            Specific version of entry, or None if not found
        """
        pass
    
    @abstractmethod
    def get_history(self, run_id: str, entry_id: str) -> List[BlackboardEntry]:
        """
        Get all versions of an entry (oldest to newest).
        
        Args:
            run_id: Run identifier
            entry_id: Entry identifier
            
        Returns:
            List of all versions, ordered by version number
        """
        pass
    
    @abstractmethod
    def query_lane(self, run_id: str, lane: LaneType) -> List[BlackboardEntry]:
        """
        Get all latest entries in a specific lane.
        
        Args:
            run_id: Run identifier
            lane: Lane to query
            
        Returns:
            List of latest versions for all entries in lane
        """
        pass
    
    @abstractmethod
    def query_run(self, run_id: str) -> Dict[LaneType, List[BlackboardEntry]]:
        """
        Get all latest entries for a run, grouped by lane.
        
        Args:
            run_id: Run identifier
            
        Returns:
            Dictionary mapping lane -> list of latest entries
        """
        pass


class InMemoryEventStore(EventStore):
    """
    Thread-safe in-memory event store implementation.
    
    Storage structure:
        events[run_id][lane][entry_id][version] = BlackboardEntry
    
    Features:
    - Thread-safe operations via RLock
    - Optional ACL enforcement
    - Efficient queries with nested dict structure
    - Full history preservation
    
    Limitations:
    - Not persistent (lost on restart)
    - Memory consumption grows with history
    - Not suitable for distributed systems
    
    For production with persistence, implement EventStore with database backend.
    """
    
    def __init__(self, enforce_acl: bool = True):
        """
        Initialize in-memory event store.
        
        Args:
            enforce_acl: Whether to enforce ACL rules on append (default: True)
        """
        # Nested dict: run_id -> lane -> entry_id -> version -> entry
        self._events: Dict[str, Dict[LaneType, Dict[str, Dict[int, BlackboardEntry]]]] = (
            defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
        )
        self._lock = RLock()
        self._enforce_acl = enforce_acl
    
    def append(self, entry: BlackboardEntry) -> None:
        """
        Append entry with validation.
        
        Validation steps:
        1. ACL enforcement (if enabled)
        2. Version sequence validation
        3. Immutability check (version must not already exist)
        
        Thread-safe operation.
        """
        with self._lock:
            # Step 1: Validate ACL
            if self._enforce_acl:
                validate_envelope(entry.envelope)
            
            # Step 2: Get existing versions using payload-based object ID
            object_id = get_object_id(entry)
            existing_versions = self._get_versions_unsafe(
                entry.envelope.run_id,
                entry.envelope.lane,
                object_id
            )
            
            # Step 3: Validate version number
            expected_version = len(existing_versions) + 1
            
            if entry.envelope.version != expected_version:
                raise VersioningError(
                    f"Version sequence error for entry '{entry.envelope.entry_id}': "
                    f"expected version {expected_version}, got {entry.envelope.version}. "
                    f"Existing versions: {existing_versions}"
                )
            
            # Step 4: Check immutability (version cannot already exist)
            if entry.envelope.version in existing_versions:
                raise VersioningError(
                    f"Version {entry.envelope.version} already exists for entry "
                    f"'{entry.envelope.entry_id}'. Event log is append-only."
                )
            
            # Step 5: Store event (append-only) using object_id
            self._events[entry.envelope.run_id][entry.envelope.lane][
                object_id
            ][entry.envelope.version] = entry
    
    def get_latest(self, run_id: str, entry_id: str) -> Optional[BlackboardEntry]:
        """Get the latest version of an entry (thread-safe)."""
        with self._lock:
            # Find entry across all lanes
            for lane_entries in self._events.get(run_id, {}).values():
                if entry_id in lane_entries:
                    versions = lane_entries[entry_id]
                    if versions:
                        max_version = max(versions.keys())
                        return versions[max_version]
            return None
    
    def get_version(
        self, 
        run_id: str, 
        entry_id: str, 
        version: int
    ) -> Optional[BlackboardEntry]:
        """Get a specific version of an entry (thread-safe)."""
        with self._lock:
            # Find entry across all lanes
            for lane_entries in self._events.get(run_id, {}).values():
                if entry_id in lane_entries:
                    return lane_entries[entry_id].get(version)
            return None
    
    def get_history(self, run_id: str, entry_id: str) -> List[BlackboardEntry]:
        """Get all versions ordered by version number (thread-safe)."""
        with self._lock:
            # Find entry across all lanes
            for lane_entries in self._events.get(run_id, {}).values():
                if entry_id in lane_entries:
                    versions = lane_entries[entry_id]
                    # Sort by version number and return entries
                    return [versions[v] for v in sorted(versions.keys())]
            return []
    
    def query_lane(self, run_id: str, lane: LaneType) -> List[BlackboardEntry]:
        """Get all latest entries in a lane (thread-safe)."""
        with self._lock:
            lane_entries = self._events.get(run_id, {}).get(lane, {})
            result = []
            
            for entry_id, versions in lane_entries.items():
                if versions:
                    max_version = max(versions.keys())
                    result.append(versions[max_version])
            
            return result
    
    def query_run(self, run_id: str) -> Dict[LaneType, List[BlackboardEntry]]:
        """Get all latest entries grouped by lane (thread-safe)."""
        with self._lock:
            result = {}
            
            for lane in LaneType:
                entries = self.query_lane(run_id, lane)
                if entries:
                    result[lane] = entries
            
            return result
    
    def _get_versions_unsafe(
        self, 
        run_id: str, 
        lane: LaneType, 
        object_id: str
    ) -> List[int]:
        """
        Get list of existing version numbers for a logical object.
        
        Uses payload-based object_id for semantic correctness.
        
        INTERNAL METHOD - NOT THREAD-SAFE (must be called within lock)
        """
        lane_entries = self._events.get(run_id, {}).get(lane, {})
        if object_id in lane_entries:
            return list(lane_entries[object_id].keys())
        return []
    
    def get_stats(self) -> Dict[str, int]:
        """
        Get event store statistics.
        
        Returns:
            Dictionary with stats: total_runs, total_entries, total_versions
        """
        with self._lock:
            stats = {
                "total_runs": len(self._events),
                "total_entries": 0,
                "total_versions": 0,
            }
            
            for run_data in self._events.values():
                for lane_data in run_data.values():
                    stats["total_entries"] += len(lane_data)
                    for versions in lane_data.values():
                        stats["total_versions"] += len(versions)
            
            return stats
    
    # ========================================================================
    # TTL-AWARE QUERY METHODS (Story 1.4)
    # ========================================================================
    
    def query_active_hypotheses(
        self, 
        run_id: str, 
        current_round: int,
    ) -> List[BlackboardEntry]:
        """
        Get only active (non-expired) hypotheses for a run.
        
        Applies TTL policy to filter out expired hypotheses based on
        current debate round and each hypothesis's ttl_rounds.
        
        Story 1.4: TTL/Staleness Policy
        
        Args:
            run_id: Run identifier
            current_round: Current debate round number (1-indexed)
            
        Returns:
            List of active HypothesisEntry objects only
            
        Example:
            >>> active = store.query_active_hypotheses("run_123", current_round=3)
            >>> len(active)  # Only hypotheses not expired by round 3
            5
        """
        # Import here to avoid circular dependency
        from .staleness import HypothesisTTLPolicy
        from .models import HypothesisEntry
        
        all_hypotheses = self.query_lane(run_id, LaneType.HYPOTHESES)
        hypothesis_entries = [h for h in all_hypotheses if isinstance(h, HypothesisEntry)]
        
        policy = HypothesisTTLPolicy(current_round)
        active, _ = policy.filter_active(hypothesis_entries)
        
        return active
    
    def query_fresh_facts(
        self, 
        run_id: str,
        min_quality: float = 0.5,
    ) -> List[BlackboardEntry]:
        """
        Get only fresh (non-stale) facts for a run.
        
        Applies staleness checking to filter out stale facts based on
        data quality flags and quality score threshold.
        
        Story 1.4: TTL/Staleness Policy
        
        Args:
            run_id: Run identifier
            min_quality: Minimum quality score threshold (0.0-1.0)
            
        Returns:
            List of fresh FactEntry objects only
            
        Example:
            >>> fresh = store.query_fresh_facts("run_123", min_quality=0.7)
            >>> len(fresh)  # Only high-quality, non-stale facts
            42
        """
        # Import here to avoid circular dependency
        from .staleness import StalenessChecker
        from .models import FactEntry
        
        all_facts = self.query_lane(run_id, LaneType.FACTS)
        fact_entries = [f for f in all_facts if isinstance(f, FactEntry)]
        
        checker = StalenessChecker(min_quality_score=min_quality)
        fresh, _ = checker.filter_fresh(fact_entries)
        
        return fresh
    
    def get_staleness_report(
        self, 
        run_id: str, 
        current_round: int,
        min_quality: float = 0.5,
    ):
        """
        Generate comprehensive staleness report for a run.
        
        Evaluates all hypotheses and facts, returning an audit-ready
        report with safety valve status.
        
        Story 1.4: TTL/Staleness Policy
        
        Args:
            run_id: Run identifier
            current_round: Current debate round
            min_quality: Minimum quality score for facts
            
        Returns:
            StalenessReport with full evaluation results
            
        Example:
            >>> report = store.get_staleness_report("run_123", current_round=3)
            >>> if report.manual_review_required:
            ...     print("SAFETY VALVE:", report.manual_review_reasons)
        """
        # Import here to avoid circular dependency
        from .staleness import generate_staleness_report
        from .models import FactEntry, HypothesisEntry
        
        all_hypotheses = self.query_lane(run_id, LaneType.HYPOTHESES)
        all_facts = self.query_lane(run_id, LaneType.FACTS)
        
        hypothesis_entries = [h for h in all_hypotheses if isinstance(h, HypothesisEntry)]
        fact_entries = [f for f in all_facts if isinstance(f, FactEntry)]
        
        return generate_staleness_report(
            run_id=run_id,
            current_round=current_round,
            hypotheses=hypothesis_entries,
            facts=fact_entries,
            min_quality=min_quality,
        )
    
    # ========================================================================
    # REPLAY METHODS (Story 1.5)
    # ========================================================================
    
    def replay_timeline(self, run_id: str):
        """
        Reconstruct complete event timeline for a run.
        
        Builds chronologically ordered timeline: facts → hypotheses → attacks → resolutions → final
        
        Story 1.5: Replay Harness + Audit Checklist
        
        Args:
            run_id: Run identifier to replay
            
        Returns:
            ReplayResult with complete timeline and metadata
            
        Example:
            >>> result = store.replay_timeline("run_123")
            >>> print(f"Timeline has {result.total_events} events")
            >>> print(f"Duration: {result.duration_seconds}s")
            >>> for event in result.timeline:
            ...     print(f"{event.timestamp}: {event.lane} - {event.entry_id}")
        """
        # Import here to avoid circular dependency
        from .replay import replay_timeline
        
        run_data = self.query_run(run_id)
        return replay_timeline(run_data)
    
    def validate_deterministic_replay(
        self,
        run_id_1: str,
        run_id_2: str,
    ):
        """
        Validate deterministic replay between two runs.
        
        Compares facts from two runs to verify deterministic behavior.
        Identical inputs MUST produce identical facts.
        
        Story 1.5: Replay Harness + Audit Checklist
        
        Args:
            run_id_1: First run identifier
            run_id_2: Second run identifier
            
        Returns:
            DeterministicValidationResult with comparison results
            
        Example:
            >>> result = store.validate_deterministic_replay("run_1", "run_2")
            >>> if result.is_deterministic:
            ...     print("✓ Deterministic replay verified")
            >>> else:
            ...     print(f"✗ Found {result.difference_count} differences")
            ...     for diff in result.differences:
            ...         print(f"  {diff}")
        """
        # Import here to avoid circular dependency
        from .replay import validate_deterministic_replay
        from .models import FactEntry
        
        # Get facts from both runs
        facts_1 = self.query_lane(run_id_1, LaneType.FACTS)
        facts_2 = self.query_lane(run_id_2, LaneType.FACTS)
        
        fact_entries_1 = [f for f in facts_1 if isinstance(f, FactEntry)]
        fact_entries_2 = [f for f in facts_2 if isinstance(f, FactEntry)]
        
        return validate_deterministic_replay(
            facts_run1=fact_entries_1,
            facts_run2=fact_entries_2,
            run_id_1=run_id_1,
            run_id_2=run_id_2,
        )
    
    def run_audit_checklist(self, run_id: str):
        """
        Run audit checklist validation for a run.
        
        Validates:
        - All hypotheses link to valid facts
        - All attacks target valid hypotheses
        - Chronological consistency
        - No duplicate entries
        
        Story 1.5: Replay Harness + Audit Checklist
        
        Args:
            run_id: Run identifier to audit
            
        Returns:
            AuditChecklistResult with validation status
            
        Example:
            >>> result = store.run_audit_checklist("run_123")
            >>> if result.all_checks_passed:
            ...     print("✓ All audit checks passed")
            >>> else:
            ...     print(f"✗ {len(result.issues)} issues found:")
            ...     for issue in result.issues:
            ...         print(f"  - {issue}")
        """
        # Import here to avoid circular dependency
        from .replay import run_audit_checklist
        
        # Replay timeline first
        replay_result = self.replay_timeline(run_id)
        
        # Run audit checklist
        return run_audit_checklist(replay_result)



