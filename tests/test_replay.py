"""
Tests for Story 1.5: Replay Harness + Audit Checklist

Comprehensive tests covering:
- Timeline reconstruction
- Deterministic replay validation  
- Audit checklist validation
- Event store replay integration
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from src.blackboard import (
    # Models
    BlackboardEnvelope,
    DataQuality,
    FactPayload,
    FactEntry,
    HypothesisPayload,
    HypothesisEntry,
    AttackPayload,
    AttackEntry,
    ResolutionPayload,
    ResolutionEntry,
    FinalPayload,
    FinalEntry,
    OverrideRecord,
    # Enums
    LaneType,
    RoleType,
    HypothesisStatus,
    ConsensusState,
    # Replay
    TimelineEvent,
    ReplayResult,
    ValidationDifference,
    DeterministicValidationResult,
    AuditChecklistResult,
    TimelineReconstructor,
    DeterministicReplayValidator,
    AuditChecklist,
    replay_timeline,
    validate_deterministic_replay,
    run_audit_checklist,
    # Event store
    InMemoryEventStore,
)


# ============================================================================
# TEST FIXTURES
# ============================================================================

def make_fact(fact_id: str, key: str, value: float, period: str = "FY2023", run_id: str = "test_run") -> FactEntry:
    """Create test fact entry."""
    return FactEntry(
        envelope=BlackboardEnvelope(
            run_id=run_id,
            entry_id=f"entry_{fact_id}",
            lane=LaneType.FACTS,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by="engine_1",
            role=RoleType.DETERMINISTIC_ENGINE,
        ),
        payload=FactPayload(
            fact_id=fact_id,
            key=key,
            value=value,
            unit="ratio",
            period=period,
            source_engine="engine_1",
            data_quality=DataQuality(quality_score=0.9),
        ),
    )


def make_hypothesis(hypothesis_id: str, linked_facts: list, run_id: str = "test_run") -> HypothesisEntry:
    """Create test hypothesis entry."""
    return HypothesisEntry(
        envelope=BlackboardEnvelope(
            run_id=run_id,
            entry_id=f"entry_{hypothesis_id}",
            lane=LaneType.HYPOTHESES,
            version=1,
            timestamp=datetime.now(timezone.utc) + timedelta(seconds=1),
            created_by="analyst_1",
            role=RoleType.ANALYST_AGENT,
        ),
        payload=HypothesisPayload(
            hypothesis_id=hypothesis_id,
            agent_id="analyst_1",
            claim="Test hypothesis",
            linked_facts=linked_facts,
            confidence=0.8,
            evidence_refs=["ref_1"],
            ttl_rounds=3,
            status=HypothesisStatus.ACTIVE,
        ),
    )


def make_attack(attack_id: str, target_hypothesis_id: str, run_id: str = "test_run") -> AttackEntry:
    """Create test attack entry."""
    return AttackEntry(
        envelope=BlackboardEnvelope(
            run_id=run_id,
            entry_id=f"entry_{attack_id}",
            lane=LaneType.ATTACKS,
            version=1,
            timestamp=datetime.now(timezone.utc) + timedelta(seconds=2),
            created_by="critic_1",
            role=RoleType.CRITIC_AGENT,
        ),
        payload=AttackPayload(
            attack_id=attack_id,
            critic_id="critic_1",
            target_hypothesis_id=target_hypothesis_id,
            contradiction_type="evidence_mismatch",
            severity="MEDIUM",
            evidence_refs=["ref_2"],
            confidence=0.7,
        ),
    )


# ============================================================================
# TIMELINE RECONSTRUCTION TESTS
# ============================================================================

class TestTimelineReconstruction:
    """Tests for TimelineReconstructor."""
    
    def test_timeline_ordered_chronologically(self):
        """Timeline should be ordered by timestamp."""
        run_data = {
            LaneType.FACTS: [make_fact("f1", "metric1", 1.0), make_fact("f2", "metric2", 2.0)],
            LaneType.HYPOTHESES: [make_hypothesis("h1", ["f1"])],
        }
        
        result = replay_timeline(run_data)
        
        assert result.total_events == 3
        # Verify chronological order
        for i in range(1, len(result.timeline)):
            assert result.timeline[i].timestamp >= result.timeline[i-1].timestamp
    
    def test_timeline_includes_all_lanes(self):
        """Timeline should include events from all provided lanes."""
        run_data = {
            LaneType.FACTS: [make_fact("f1", "metric1", 1.0)],
            LaneType.HYPOTHESES: [make_hypothesis("h1", ["f1"])],
            LaneType.ATTACKS: [make_attack("a1", "h1")],
        }
        
        result = replay_timeline(run_data)
        
        assert LaneType.FACTS in result.lanes_present
        assert LaneType.HYPOTHESES in result.lanes_present
        assert LaneType.ATTACKS in result.lanes_present
        assert result.total_events == 3
    
    def test_timeline_captures_duration(self):
        """Timeline should capture start/end times and duration."""
        run_data = {
            LaneType.FACTS: [make_fact("f1", "metric1", 1.0)],
        }
        
        result = replay_timeline(run_data)
        
        assert result.start_time is not None
        assert result.end_time is not None
        assert result.duration_seconds >= 0
    
    def test_empty_timeline(self):
        """Empty run data should produce empty timeline."""
        result = replay_timeline({})
        
        assert result.total_events == 0
        assert len(result.timeline) == 0
        assert len(result.lanes_present) == 0
    
    def test_get_events_by_lane(self):
        """Should filter events by lane correctly."""
        run_data = {
            LaneType.FACTS: [make_fact("f1", "metric1", 1.0), make_fact("f2", "metric2", 2.0)],
            LaneType.HYPOTHESES: [make_hypothesis("h1", ["f1"])],
        }
        
        result = replay_timeline(run_data)
        facts = result.get_events_by_lane(LaneType.FACTS)
        
        assert len(facts) == 2
        assert all(e.lane == LaneType.FACTS for e in facts)
    
    def test_get_events_by_role(self):
        """Should filter events by role correctly."""
        run_data = {
            LaneType.FACTS: [make_fact("f1", "metric1", 1.0)],
            LaneType.HYPOTHESES: [make_hypothesis("h1", ["f1"])],
        }
        
        result = replay_timeline(run_data)
        analyst_events = result.get_events_by_role(RoleType.ANALYST_AGENT)
        
        assert len(analyst_events) == 1
        assert analyst_events[0].role == RoleType.ANALYST_AGENT


# ============================================================================
# DETERMINISTIC REPLAY TESTS
# ============================================================================

class TestDeterministicReplay:
    """Tests for DeterministicReplayValidator."""
    
    def test_identical_facts_are_deterministic(self):
        """Identical facts should pass deterministic validation."""
        facts_run1 = [make_fact("f1", "metric1", 1.5, run_id="run1")]
        facts_run2 = [make_fact("f1", "metric1", 1.5, run_id="run2")]
        
        result = validate_deterministic_replay(facts_run1, facts_run2)
        
        assert result.is_deterministic
        assert result.difference_count == 0
        assert result.facts_compared == 1
    
    def test_different_values_detected(self):
        """Different fact values should be detected."""
        facts_run1 = [make_fact("f1", "metric1", 1.5, run_id="run1")]
        facts_run2 = [make_fact("f1", "metric1", 2.0, run_id="run2")]  # Different value
        
        result = validate_deterministic_replay(facts_run1, facts_run2)
        
        assert not result.is_deterministic
        assert result.difference_count == 1
        assert "value" in str(result.differences[0])
    
    def test_missing_fact_detected(self):
        """Missing facts should be detected."""
        facts_run1 = [
            make_fact("f1", "metric1", 1.5, run_id="run1"),
            make_fact("f2", "metric2", 2.0, run_id="run1"),
        ]
        facts_run2 = [make_fact("f1", "metric1", 1.5, run_id="run2")]  # Missing f2
        
        result = validate_deterministic_replay(facts_run1, facts_run2)
        
        assert not result.is_deterministic
        assert result.difference_count == 1
    
    def test_extra_fact_detected(self):
        """Extra facts should be detected."""
        facts_run1 = [make_fact("f1", "metric1", 1.5, run_id="run1")]
        facts_run2 = [
            make_fact("f1", "metric1", 1.5, run_id="run2"),
            make_fact("f2", "metric2", 2.0, run_id="run2"),  # Extra
        ]
        
        result = validate_deterministic_replay(facts_run1, facts_run2)
        
        assert not result.is_deterministic
        assert result.difference_count == 1
    
    def test_quality_score_differences_detected(self):
        """Quality score differences should be detected."""
        fact1 = make_fact("f1", "metric1", 1.5, run_id="run1")
        fact2 = make_fact("f1", "metric1", 1.5, run_id="run2")
        # Change quality score
        fact2.payload.data_quality.quality_score = 0.5
        
        result = validate_deterministic_replay([fact1], [fact2])
        
        assert not result.is_deterministic
        assert any("quality_score" in str(d) for d in result.differences)


# ============================================================================
# AUDIT CHECKLIST TESTS
# ============================================================================

class TestAuditChecklist:
    """Tests for AuditChecklist."""
    
    def test_valid_audit_trail_passes(self):
        """Valid audit trail should pass all checks."""
        fact = make_fact("f1", "metric1", 1.0)
        hypothesis = make_hypothesis("h1", ["f1"])
        attack = make_attack("a1", "h1")
        
        run_data = {
            LaneType.FACTS: [fact],
            LaneType.HYPOTHESES: [hypothesis],
            LaneType.ATTACKS: [attack],
        }
        
        timeline = replay_timeline(run_data)
        result = run_audit_checklist(timeline)
        
        assert result.all_checks_passed
        assert len(result.issues) == 0
        assert result.checks_passed == result.checks_run
    
    def test_hypothesis_with_invalid_fact_link_detected(self):
        """Hypothesis linking to non-existent fact should fail audit."""
        hypothesis = make_hypothesis("h1", ["nonexistent_fact"])
        
        run_data = {
            LaneType.HYPOTHESES: [hypothesis],
        }
        
        timeline = replay_timeline(run_data)
        result = run_audit_checklist(timeline)
        
        assert not result.all_checks_passed
        assert any("non-existent fact" in issue for issue in result.issues)
    
    def test_attack_with_invalid_hypothesis_target_detected(self):
        """Attack targeting non-existent hypothesis should fail audit."""
        attack = make_attack("a1", "nonexistent_hypothesis")
        
        run_data = {
            LaneType.ATTACKS: [attack],
        }
        
        timeline = replay_timeline(run_data)
        result = run_audit_checklist(timeline)
        
        assert not result.all_checks_passed
        assert any("non-existent hypothesis" in issue for issue in result.issues)
    
    def test_chronological_consistency_validated(self):
        """Chronological consistency should be validated."""
        # Timeline reconstruction already ensures order, but test explicit check
        fact = make_fact("f1", "metric1", 1.0)
        hypothesis = make_hypothesis("h1", ["f1"])
        
        run_data = {
            LaneType.FACTS: [fact],
            LaneType.HYPOTHESES: [hypothesis],
        }
        
        timeline = replay_timeline(run_data)
        result = run_audit_checklist(timeline)
        
        assert result.all_checks_passed


# ============================================================================
# EVENT STORE INTEGRATION TESTS
# ============================================================================

class TestEventStoreReplayIntegration:
    """Tests for replay methods in InMemoryEventStore."""
    
    @pytest.fixture
    def store_with_complete_run(self):
        """Create store with a complete run."""
        store = InMemoryEventStore(enforce_acl=False)
        run_id = "test_run"
        
        # Add facts
        fact1 = make_fact("f1", "metric1", 1.5, run_id=run_id)
        fact2 = make_fact("f2", "metric2", 2.0, run_id=run_id)
        store.append(fact1)
        store.append(fact2)
        
        # Add hypothesis
        hypothesis = make_hypothesis("h1", ["f1", "f2"], run_id=run_id)
        store.append(hypothesis)
        
        # Add attack
        attack = make_attack("a1", "h1", run_id=run_id)
        store.append(attack)
        
        return store, run_id
    
    def test_replay_timeline_from_store(self, store_with_complete_run):
        """Should replay complete timeline from store."""
        store, run_id = store_with_complete_run
        
        result = store.replay_timeline(run_id)
        
        assert result.run_id == run_id
        assert result.total_events == 4
        assert len(result.lanes_present) == 3
    
    def test_run_audit_checklist_from_store(self, store_with_complete_run):
        """Should run audit checklist from store."""
        store, run_id = store_with_complete_run
        
        result = store.run_audit_checklist(run_id)
        
        assert result.all_checks_passed
        assert result.run_id == run_id
    
    def test_validate_deterministic_replay_from_store(self):
        """Should validate deterministic replay between two store runs."""
        store = InMemoryEventStore(enforce_acl=False)
        
        # Run 1
        fact1a = make_fact("f1", "metric1", 1.5, run_id="run1")
        fact1b = make_fact("f2", "metric2", 2.0, run_id="run1")
        store.append(fact1a)
        store.append(fact1b)
        
        # Run 2 (identical)
        fact2a = make_fact("f1", "metric1", 1.5, run_id="run2")
        fact2b = make_fact("f2", "metric2", 2.0, run_id="run2")
        store.append(fact2a)
        store.append(fact2b)
        
        result = store.validate_deterministic_replay("run1", "run2")
        
        assert result.is_deterministic
        assert result.facts_compared == 2


# ============================================================================
# EDGE CASES
# ============================================================================

class TestReplayEdgeCases:
    """Edge cases and boundary conditions."""
    
    def test_timeline_with_single_event(self):
        """Timeline with single event should work."""
        run_data = {LaneType.FACTS: [make_fact("f1", "metric1", 1.0)]}
        
        result = replay_timeline(run_data)
        
        assert result.total_events == 1
        assert result.start_time == result.end_time
        assert result.duration_seconds == 0.0
    
    def test_deterministic_validation_empty_runs(self):
        """Deterministic validation with empty runs should pass."""
        result = validate_deterministic_replay([], [])
        
        assert result.is_deterministic
        assert result.facts_compared == 0
    
    def test_audit_checklist_empty_timeline(self):
        """Audit checklist on empty timeline should pass."""
        result = replay_timeline({})
        audit = run_audit_checklist(result)
        
        assert audit.all_checks_passed
    
    def test_serialization_to_dict(self):
        """All result types should serialize to dict."""
        run_data = {LaneType.FACTS: [make_fact("f1", "metric1", 1.0)]}
        replay = replay_timeline(run_data)
        
        replay_dict = replay.to_dict()
        assert "run_id" in replay_dict
        assert "total_events" in replay_dict
        
        # Test deterministic result serialization
        validator = DeterministicReplayValidator()
        det_result = validator.validate([], [])
        det_dict = det_result.to_dict()
        assert "is_deterministic" in det_dict
        
        # Test audit result serialization
        audit = run_audit_checklist(replay)
        audit_dict = audit.to_dict()
        assert "all_checks_passed" in audit_dict
