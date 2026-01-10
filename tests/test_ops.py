"""
Test Suite for EPIC 7: Production Ops (Observability, SLA, Safety)

Stories:
- 7.1: Run Timeline Trace
- 7.2: Error Handling + Safe Fallback Modes
- 7.3: Policy Enforcement (No Silent Success)
"""

import pytest
from datetime import datetime, timezone
from uuid import uuid4

from src.blackboard import (
    # Constants
    LaneType,
    RoleType,
    ConsensusState,
    # Ops - Timeline
    TimelineEvent,
    RunTimeline,
    TimelineTracer,
    # Ops - Fallback
    FallbackMode,
    FallbackResult,
    SafeFallbackHandler,
    # Ops - Policy
    PolicyType,
    PolicyViolation,
    PolicyEnforcer,
    # For test data
    BlackboardEnvelope,
    FactPayload,
    FactEntry,
    HypothesisPayload,
    HypothesisEntry,
    AttackPayload,
    AttackEntry,
    ResolutionPayload,
    ResolutionEntry,
    DataQuality,
    InMemoryEventStore,
)


# ============================================================================
# TEST FIXTURES
# ============================================================================

def make_envelope(
    lane: LaneType = LaneType.FACTS,
    role: RoleType = RoleType.DETERMINISTIC_ENGINE,
    run_id: str = "test_run",
) -> BlackboardEnvelope:
    """Create a test envelope."""
    return BlackboardEnvelope(
        entry_id=str(uuid4()),
        run_id=run_id,
        timestamp=datetime.now(timezone.utc),
        version=1,
        lane=lane,
        created_by="test",
        role=role,
    )


def make_fact(
    fact_id: str = None,
    key: str = "revenue",
    value: float = 1000.0,
    run_id: str = "test_run",
) -> FactEntry:
    """Create a test fact."""
    return FactEntry(
        envelope=make_envelope(LaneType.FACTS, RoleType.DETERMINISTIC_ENGINE, run_id),
        payload=FactPayload(
            fact_id=fact_id or str(uuid4()),
            key=key,
            value=value,
            period="2024Q1",
            source_engine="test_engine",
            data_quality=DataQuality(quality_score=0.9, is_stale=False),
        ),
    )


def make_hypothesis(
    hyp_id: str = None,
    claim: str = "Test hypothesis",
    evidence_refs: list = None,
    run_id: str = "test_run",
) -> HypothesisEntry:
    """Create a test hypothesis."""
    # Use provided evidence_refs or default
    refs = evidence_refs if evidence_refs is not None else ["ref1", "ref2"]
    return HypothesisEntry(
        envelope=make_envelope(LaneType.HYPOTHESES, RoleType.ANALYST_AGENT, run_id),
        payload=HypothesisPayload(
            hypothesis_id=hyp_id or str(uuid4()),
            agent_id="analyst_1",
            claim=claim,
            confidence=0.8,
            linked_facts=["f1", "f2"],
            evidence_refs=refs,
            ttl_rounds=3,
        ),
    )


def make_attack(
    attack_id: str = None,
    target: str = "h1",
    run_id: str = "test_run",
) -> AttackEntry:
    """Create a test attack."""
    return AttackEntry(
        envelope=make_envelope(LaneType.ATTACKS, RoleType.CRITIC_AGENT, run_id),
        payload=AttackPayload(
            attack_id=attack_id or str(uuid4()),
            target_hypothesis_id=target,
            critic_id="critic_1",
            contradiction_type="data_contradiction",
            severity="medium",
            evidence_refs=["ref1"],
            confidence=0.7,
        ),
    )


def make_resolution(
    resolution_id: str = None,
    run_id: str = "test_run",
) -> ResolutionEntry:
    """Create a test resolution."""
    return ResolutionEntry(
        envelope=make_envelope(LaneType.RESOLUTIONS, RoleType.MEDIATOR, run_id),
        payload=ResolutionPayload(
            resolution_id=resolution_id or str(uuid4()),
            resolved_items=["a1"],
            unresolved_items=[],
            rationale="Test resolution with sufficient rationale",
            convergence_score=0.8,
            debate_quality=0.75,
        ),
    )


# ============================================================================
# STORY 7.1: TIMELINE TESTS
# ============================================================================

class TestTimelineEvent:
    """Test TimelineEvent model."""
    
    def test_event_creation(self):
        """Event created with required fields."""
        event = TimelineEvent(
            timestamp=datetime.now(timezone.utc),
            event_type="fact_added",
            entry_id="e1",
            lane=LaneType.FACTS,
            role=RoleType.DETERMINISTIC_ENGINE,
            version=1,
            summary="Test event",
        )
        
        assert event.event_type == "fact_added"
        assert event.lane == LaneType.FACTS


class TestRunTimeline:
    """Test RunTimeline model."""
    
    def test_timeline_creation(self):
        """Timeline created with required fields."""
        timeline = RunTimeline(
            run_id="test_run",
            facts_count=5,
            hypotheses_count=3,
        )
        
        assert timeline.run_id == "test_run"
        assert timeline.facts_count == 5
    
    def test_total_events(self):
        """Total events calculated correctly."""
        event = TimelineEvent(
            timestamp=datetime.now(timezone.utc),
            event_type="fact_added",
            entry_id="e1",
            lane=LaneType.FACTS,
            role=RoleType.DETERMINISTIC_ENGINE,
            version=1,
            summary="Test",
        )
        
        timeline = RunTimeline(
            run_id="test",
            events=[event, event],
        )
        
        assert timeline.total_events == 2
    
    def test_get_summary(self):
        """Summary generated correctly."""
        timeline = RunTimeline(
            run_id="test_run",
            facts_count=5,
            hypotheses_count=3,
            duration_seconds=1.5,
        )
        
        summary = timeline.get_summary()
        
        assert "test_run" in summary
        assert "Facts: 5" in summary


class TestTimelineTracer:
    """Test TimelineTracer class."""
    
    def test_trace_empty_run(self):
        """Trace run with no events."""
        store = InMemoryEventStore()
        tracer = TimelineTracer()
        
        timeline = tracer.trace_run("empty_run", store)
        
        assert timeline.run_id == "empty_run"
        assert timeline.total_events == 0
    
    def test_trace_run_with_events(self):
        """Trace run with multiple events."""
        store = InMemoryEventStore(enforce_acl=False)
        tracer = TimelineTracer()
        
        # Add entries
        fact = make_fact(run_id="test_run")
        hyp = make_hypothesis(run_id="test_run")
        
        store.append(fact)
        store.append(hyp)
        
        timeline = tracer.trace_run("test_run", store)
        
        assert timeline.facts_count == 1
        assert timeline.hypotheses_count == 1
        assert timeline.total_events == 2
    
    def test_export_text(self):
        """Export timeline as text."""
        tracer = TimelineTracer()
        
        timeline = RunTimeline(
            run_id="test",
            duration_seconds=1.0,
        )
        
        text = tracer.export_timeline(timeline, format="text")
        
        assert "Run Timeline" in text
        assert "test" in text


# ============================================================================
# STORY 7.2: FALLBACK TESTS
# ============================================================================

class TestFallbackMode:
    """Test FallbackMode enum."""
    
    def test_all_modes_defined(self):
        """All fallback modes exist."""
        assert FallbackMode.BENCHMARK_UNAVAILABLE
        assert FallbackMode.DEBATE_FAILED
        assert FallbackMode.TIMEOUT
        assert FallbackMode.DATA_QUALITY


class TestFallbackResult:
    """Test FallbackResult model."""
    
    def test_result_creation(self):
        """Result created with required fields."""
        result = FallbackResult(
            mode=FallbackMode.BENCHMARK_UNAVAILABLE,
            original_error="Test error",
            fallback_action="Test action",
        )
        
        assert result.mode == FallbackMode.BENCHMARK_UNAVAILABLE
        assert result.manual_review_required is True
    
    def test_to_log_entry(self):
        """Log entry formatted correctly."""
        result = FallbackResult(
            mode=FallbackMode.DEBATE_FAILED,
            original_error="Error",
            fallback_action="Action",
        )
        
        log = result.to_log_entry()
        
        assert "[FALLBACK]" in log
        assert "debate_failed" in log


class TestSafeFallbackHandler:
    """Test SafeFallbackHandler class."""
    
    def test_handle_benchmark_unavailable(self):
        """Handle missing benchmark."""
        handler = SafeFallbackHandler()
        
        result = handler.handle_benchmark_unavailable("Technology")
        
        assert result.mode == FallbackMode.BENCHMARK_UNAVAILABLE
        assert result.manual_review_required is True
        assert result.consensus_state == ConsensusState.WEIGHTED
    
    def test_handle_debate_failure(self):
        """Handle debate failure → UNRESOLVED."""
        handler = SafeFallbackHandler()
        
        error = ValueError("Debate failed")
        result = handler.handle_debate_failure(error)
        
        assert result.mode == FallbackMode.DEBATE_FAILED
        assert result.consensus_state == ConsensusState.UNRESOLVED
        assert result.manual_review_required is True
    
    def test_handle_timeout(self):
        """Handle timeout condition."""
        handler = SafeFallbackHandler()
        
        result = handler.handle_timeout("run_1", 30.0, "debate")
        
        assert result.mode == FallbackMode.TIMEOUT
        assert result.manual_review_required is True
    
    def test_fallback_log(self):
        """Fallbacks logged correctly."""
        handler = SafeFallbackHandler()
        
        handler.handle_benchmark_unavailable("Technology")
        handler.handle_debate_failure(ValueError("Test"))
        
        log = handler.get_fallback_log()
        
        assert len(log) == 2


# ============================================================================
# STORY 7.3: POLICY TESTS
# ============================================================================

class TestPolicyType:
    """Test PolicyType enum."""
    
    def test_all_types_defined(self):
        """All policy types exist."""
        assert PolicyType.EVIDENCE_MINIMUM
        assert PolicyType.HYPOTHESIS_GROUNDING
        assert PolicyType.ATTACK_EVIDENCE
        assert PolicyType.RESOLUTION_RATIONALE


class TestPolicyViolation:
    """Test PolicyViolation model."""
    
    def test_violation_creation(self):
        """Violation created with required fields."""
        violation = PolicyViolation(
            policy=PolicyType.EVIDENCE_MINIMUM,
            entry_id="e1",
            lane=LaneType.HYPOTHESES,
            reason="No evidence",
            blocked=True,
        )
        
        assert violation.policy == PolicyType.EVIDENCE_MINIMUM
        assert violation.blocked is True
    
    def test_to_log_entry(self):
        """Log entry formatted correctly."""
        violation = PolicyViolation(
            policy=PolicyType.EVIDENCE_MINIMUM,
            entry_id="e1",
            lane=LaneType.HYPOTHESES,
            reason="No evidence",
            blocked=True,
        )
        
        log = violation.to_log_entry()
        
        assert "[POLICY-BLOCKED]" in log


class TestPolicyEnforcer:
    """Test PolicyEnforcer class."""
    
    def test_check_hypothesis_with_evidence(self):
        """Hypothesis with evidence passes."""
        enforcer = PolicyEnforcer()
        
        hyp = make_hypothesis(evidence_refs=["ref1", "ref2"])
        
        violation = enforcer.check_entry(hyp)
        
        assert violation is None
    
    def test_check_hypothesis_without_evidence(self):
        """Hypothesis without evidence fails."""
        enforcer = PolicyEnforcer()
        
        hyp = make_hypothesis(evidence_refs=[])
        
        violation = enforcer.check_entry(hyp)
        
        assert violation is not None
        assert violation.policy == PolicyType.EVIDENCE_MINIMUM
        assert violation.blocked is True
    
    def test_enforce_no_silent_success(self):
        """Silent success detection works."""
        enforcer = PolicyEnforcer()
        
        # Hypothesis with no evidence
        hyp = make_hypothesis(evidence_refs=[])
        
        violations = enforcer.enforce_no_silent_success([hyp], [])
        
        assert len(violations) >= 1
    
    def test_strict_vs_warn_mode(self):
        """Strict mode blocks, warn mode warns."""
        strict_enforcer = PolicyEnforcer(strict_mode=True)
        warn_enforcer = PolicyEnforcer(strict_mode=False)
        
        hyp = make_hypothesis(evidence_refs=[])
        
        strict_violation = strict_enforcer.check_entry(hyp)
        warn_violation = warn_enforcer.check_entry(hyp)
        
        assert strict_violation.blocked is True
        assert warn_violation.blocked is False
    
    def test_violation_counts(self):
        """Violation counts calculated correctly."""
        enforcer = PolicyEnforcer(strict_mode=True)
        
        hyp = make_hypothesis(evidence_refs=[])
        enforcer.check_entry(hyp)
        
        assert enforcer.get_blocked_count() == 1
        assert enforcer.get_warned_count() == 0


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestOpsIntegration:
    """Integration tests for full ops flow."""
    
    def test_timeline_with_fallback(self):
        """Timeline captures fallback scenario."""
        store = InMemoryEventStore(enforce_acl=False)
        tracer = TimelineTracer()
        handler = SafeFallbackHandler()
        
        # Add some entries
        store.append(make_fact(run_id="fallback_test"))
        
        # Trigger fallback
        fallback = handler.handle_benchmark_unavailable("Technology")
        
        # Get timeline
        timeline = tracer.trace_run("fallback_test", store)
        
        assert timeline.facts_count == 1
        assert fallback.manual_review_required is True
    
    def test_policy_enforcement_in_pipeline(self):
        """Policy enforcement blocks bad entries."""
        enforcer = PolicyEnforcer(strict_mode=True)
        
        # Good hypothesis
        good_hyp = make_hypothesis(evidence_refs=["ref1"])
        assert enforcer.check_entry(good_hyp) is None
        
        # Bad hypothesis  
        bad_hyp = make_hypothesis(evidence_refs=[])
        violation = enforcer.check_entry(bad_hyp)
        assert violation is not None
        assert violation.blocked is True
    
    def test_imports_from_blackboard(self):
        """All ops exports accessible from blackboard."""
        from src.blackboard import (
            TimelineEvent,
            RunTimeline,
            TimelineTracer,
            FallbackMode,
            FallbackResult,
            SafeFallbackHandler,
            PolicyType,
            PolicyViolation,
            PolicyEnforcer,
        )
        
        assert TimelineTracer
        assert SafeFallbackHandler
        assert PolicyEnforcer
