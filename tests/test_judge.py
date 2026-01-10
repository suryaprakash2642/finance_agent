"""
Test Suite for EPIC 6: Executive Summary Judge (IC Memo Output)

Stories:
- 6.1: Judge Decision Rubric + Output Contract
- 6.2: Kill-Switch Monitoring Checklist
- 6.3: Audit Bundle Generator
"""

import pytest
from datetime import datetime, timezone
from uuid import uuid4

from src.blackboard import (
    # Enums
    ConvictionLevel,
    UncertaintySource,
    KillSwitchStatus,
    ConsensusState,
    # Models
    KillSwitch,
    JudgeDecision,
    EvidenceMapping,
    AuditBundle,
    # Classes
    JudgeDecisionBuilder,
    KillSwitchGenerator,
    AuditBundleGenerator,
    FAILURE_MODES,
    # For test data
    LaneType,
    RoleType,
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
)
from src.blackboard.debate.models import DebateResult, DebateMetrics
from src.blackboard.correlation.models import OverrideTrace, RuleSeverity, RuleAction


# ============================================================================
# TEST FIXTURES
# ============================================================================

def make_envelope(lane: LaneType = LaneType.FACTS, role: RoleType = RoleType.DETERMINISTIC_ENGINE) -> BlackboardEnvelope:
    """Create a test envelope."""
    return BlackboardEnvelope(
        entry_id=str(uuid4()),
        run_id="test_run",
        timestamp=datetime.now(timezone.utc),
        version=1,
        lane=lane,
        created_by="test",
        role=role,
    )


def make_fact(fact_id: str = "f1", key: str = "revenue", value: float = 1000.0) -> FactEntry:
    """Create a test fact."""
    return FactEntry(
        envelope=make_envelope(LaneType.FACTS, RoleType.DETERMINISTIC_ENGINE),
        payload=FactPayload(
            fact_id=fact_id,
            key=key,
            value=value,
            period="2024Q1",
            source_engine="test_engine",
            data_quality=DataQuality(quality_score=0.9, is_stale=False),
        ),
    )


def make_hypothesis(
    hyp_id: str = "h1",
    claim: str = "Test hypothesis",
    confidence: float = 0.8,
) -> HypothesisEntry:
    """Create a test hypothesis."""
    return HypothesisEntry(
        envelope=make_envelope(LaneType.HYPOTHESES, RoleType.ANALYST_AGENT),
        payload=HypothesisPayload(
            hypothesis_id=hyp_id,
            agent_id="analyst_1",
            claim=claim,
            confidence=confidence,
            linked_facts=["f1", "f2"],
            evidence_refs=["ref1", "ref2"],
            ttl_rounds=3,
        ),
    )


def make_attack(attack_id: str = "a1", target: str = "h1") -> AttackEntry:
    """Create a test attack."""
    return AttackEntry(
        envelope=make_envelope(LaneType.ATTACKS, RoleType.CRITIC_AGENT),
        payload=AttackPayload(
            attack_id=attack_id,
            target_hypothesis_id=target,
            critic_id="critic_1",
            contradiction_type="data_contradiction",
            severity="medium",
            evidence_refs=["ref1"],
            confidence=0.7,
        ),
    )


def make_resolution(resolution_id: str = "r1", resolved: list = None) -> ResolutionEntry:
    """Create a test resolution."""
    return ResolutionEntry(
        envelope=make_envelope(LaneType.RESOLUTIONS, RoleType.MEDIATOR),
        payload=ResolutionPayload(
            resolution_id=resolution_id,
            resolved_items=resolved or ["a1"],
            unresolved_items=[],
            rationale="Test resolution",
            convergence_score=0.8,
            debate_quality=0.75,
        ),
    )


def make_debate_result(
    score: float = 75.0,
    confidence: float = 0.8,
    state: ConsensusState = ConsensusState.CONSENSUS,
) -> DebateResult:
    """Create a test debate result."""
    from src.blackboard.debate.models import DebateState, TerminationReason
    now = datetime.now(timezone.utc)
    return DebateResult(
        run_id="test_run",
        state=DebateState.CONVERGED,
        termination_reason=TerminationReason.CONVERGENCE_ACHIEVED,
        rounds=[],
        metrics=DebateMetrics(
            convergence_score=0.8,
            debate_quality=0.75,
            trajectory=[20, 15, 10],
            total_rounds=3,
        ),
        final_analyst_score=score + 5,
        final_critic_score=score - 5,
        final_gap=10.0,
        consensus_state=state,
        composite_score=score,
        composite_confidence=confidence,
        manual_review_required=False,
        started_at=now,
        ended_at=now,
        duration_seconds=5.0,
    )


def make_override_trace(
    rule_id: str = "CAP001",
    action: RuleAction = RuleAction.CAP,
) -> OverrideTrace:
    """Create a test override trace."""
    return OverrideTrace(
        rule_id=rule_id,
        rule_name="Test Rule",
        severity=RuleSeverity.HIGH,
        action=action,
        triggering_facts=[{"fact_key": "debt_to_equity", "value": 4.0}],
        thresholds={"debt_to_equity": 3.0},
        score_before=80.0,
        score_after=50.0,
        impact="Capped score at 50",
    )


# ============================================================================
# STORY 6.1: JUDGE DECISION TESTS
# ============================================================================

class TestConvictionLevel:
    """Test conviction level enum."""
    
    def test_all_levels_defined(self):
        """All conviction levels exist."""
        assert ConvictionLevel.HIGH
        assert ConvictionLevel.MEDIUM
        assert ConvictionLevel.LOW
        assert ConvictionLevel.VERY_LOW


class TestUncertaintySource:
    """Test uncertainty source enum."""
    
    def test_all_sources_defined(self):
        """All uncertainty sources exist."""
        assert UncertaintySource.DATA_QUALITY
        assert UncertaintySource.DEBATE_DISAGREEMENT
        assert UncertaintySource.EVIDENCE_GAP
        assert UncertaintySource.BENCHMARK_MISSING


class TestJudgeDecision:
    """Test JudgeDecision model."""
    
    def test_decision_creation(self):
        """Decision created with required fields."""
        decision = JudgeDecision(
            run_id="test_run",
            score=75.0,
            confidence=0.8,
            state=ConsensusState.CONSENSUS,
            manual_review_required=False,
            bull_thesis="Strong fundamentals",
            bear_thesis="High leverage",
            conviction=ConvictionLevel.MEDIUM,
            spof="No SPOF identified",
        )
        
        assert decision.score == 75.0
        assert decision.conviction == ConvictionLevel.MEDIUM
    
    def test_kill_switch_summary(self):
        """Kill-switch summary formatted correctly."""
        ks = KillSwitch(
            indicator="quick_ratio",
            failure_mode="liquidity_crisis",
            current_value=0.4,
            threshold=0.5,
            status=KillSwitchStatus.TRIGGERED,
        )
        
        decision = JudgeDecision(
            run_id="test_run",
            score=50.0,
            confidence=0.6,
            state=ConsensusState.WEIGHTED,
            manual_review_required=True,
            bull_thesis="Test",
            bear_thesis="Test",
            conviction=ConvictionLevel.LOW,
            spof="Test",
            kill_switches=[ks],
        )
        
        summary = decision.get_kill_switch_summary()
        assert "1 triggered" in summary
        assert "quick_ratio" in summary


class TestJudgeDecisionBuilder:
    """Test JudgeDecisionBuilder class."""
    
    def test_build_basic_decision(self):
        """Build decision with minimal inputs."""
        builder = JudgeDecisionBuilder(
            run_id="test_run",
            debate_result=make_debate_result(),
        )
        
        decision = builder.build_decision()
        
        assert decision.run_id == "test_run"
        assert decision.score == 75.0
        assert "BULL THESIS" in decision.bull_thesis
        assert "BEAR THESIS" in decision.bear_thesis
    
    def test_conviction_high(self):
        """High conviction when score >= 80 and confidence >= 0.8."""
        builder = JudgeDecisionBuilder(
            run_id="test",
            debate_result=make_debate_result(
                score=85.0,
                confidence=0.85,
                state=ConsensusState.CONSENSUS,
            ),
        )
        
        decision = builder.build_decision()
        
        assert decision.conviction == ConvictionLevel.HIGH
    
    def test_conviction_very_low(self):
        """Very low conviction when unresolved and low confidence."""
        builder = JudgeDecisionBuilder(
            run_id="test",
            debate_result=make_debate_result(
                score=40.0,
                confidence=0.4,
                state=ConsensusState.UNRESOLVED,
            ),
        )
        
        decision = builder.build_decision()
        
        assert decision.conviction == ConvictionLevel.VERY_LOW
    
    def test_uncertainty_sources_detected(self):
        """Uncertainty sources identified correctly."""
        builder = JudgeDecisionBuilder(
            run_id="test",
            debate_result=make_debate_result(
                state=ConsensusState.WEIGHTED,
            ),
            unresolved_items=["a1"],
            benchmark_available=False,
        )
        
        decision = builder.build_decision()
        
        assert UncertaintySource.DEBATE_DISAGREEMENT in decision.uncertainty_sources
        assert UncertaintySource.BENCHMARK_MISSING in decision.uncertainty_sources
        assert UncertaintySource.UNRESOLVED_ATTACKS in decision.uncertainty_sources
    
    def test_bull_thesis_with_positive_facts(self):
        """Bull thesis includes positive facts."""
        builder = JudgeDecisionBuilder(
            run_id="test",
            facts={
                "revenue_growth_pct": 15.0,
                "return_on_equity": 0.20,
            },
        )
        
        decision = builder.build_decision()
        
        assert "Revenue growing" in decision.bull_thesis
        assert "ROE" in decision.bull_thesis
    
    def test_bear_thesis_with_negative_facts(self):
        """Bear thesis includes negative facts."""
        builder = JudgeDecisionBuilder(
            run_id="test",
            facts={
                "debt_to_equity": 4.0,
                "going_concern_flag": True,
            },
            unresolved_items=["a1", "a2"],
        )
        
        decision = builder.build_decision()
        
        assert "leverage" in decision.bear_thesis
        assert "Going concern" in decision.bear_thesis
        assert "unresolved" in decision.bear_thesis


# ============================================================================
# STORY 6.2: KILL-SWITCH TESTS
# ============================================================================

class TestKillSwitch:
    """Test KillSwitch model."""
    
    def test_kill_switch_creation(self):
        """Kill-switch created with required fields."""
        ks = KillSwitch(
            indicator="quick_ratio",
            failure_mode="liquidity_crisis",
            current_value=0.4,
            threshold=0.5,
            status=KillSwitchStatus.TRIGGERED,
        )
        
        assert ks.indicator == "quick_ratio"
        assert ks.status == KillSwitchStatus.TRIGGERED
    
    def test_display_string(self):
        """Display string formatted correctly."""
        ks = KillSwitch(
            indicator="quick_ratio",
            failure_mode="liquidity_crisis",
            current_value=0.4,
            threshold=0.5,
            status=KillSwitchStatus.TRIGGERED,
        )
        
        display = ks.to_display_string()
        
        assert "quick_ratio" in display
        assert "0.40" in display
        assert "0.5" in display


class TestKillSwitchGenerator:
    """Test KillSwitchGenerator class."""
    
    def test_failure_modes_defined(self):
        """Failure modes defined."""
        assert len(FAILURE_MODES) >= 5
        assert "liquidity_crisis" in FAILURE_MODES
        assert "debt_spiral" in FAILURE_MODES
    
    def test_generate_checklist(self):
        """Generate checklist from facts."""
        generator = KillSwitchGenerator()
        
        checklist = generator.generate_checklist({
            "quick_ratio": 0.4,
            "interest_coverage_ratio": 0.8,
        })
        
        assert len(checklist) == 2
    
    def test_triggered_status(self):
        """Triggered when below threshold."""
        generator = KillSwitchGenerator()
        
        checklist = generator.generate_checklist({
            "quick_ratio": 0.3,  # Below 0.5 threshold
        })
        
        ks = next(k for k in checklist if k.indicator == "quick_ratio")
        assert ks.status == KillSwitchStatus.TRIGGERED
    
    def test_warning_status(self):
        """Warning when approaching threshold."""
        generator = KillSwitchGenerator()
        
        checklist = generator.generate_checklist({
            "quick_ratio": 0.6,  # Threshold 0.5, buffer 0.2
        })
        
        ks = next(k for k in checklist if k.indicator == "quick_ratio")
        assert ks.status == KillSwitchStatus.WARNING
    
    def test_safe_status(self):
        """Safe when well above threshold."""
        generator = KillSwitchGenerator()
        
        checklist = generator.generate_checklist({
            "quick_ratio": 2.0,  # Well above 0.5 threshold
        })
        
        ks = next(k for k in checklist if k.indicator == "quick_ratio")
        assert ks.status == KillSwitchStatus.SAFE
    
    def test_sorted_by_status(self):
        """Checklist sorted by status (triggered first)."""
        generator = KillSwitchGenerator()
        
        checklist = generator.generate_checklist({
            "quick_ratio": 0.3,  # Triggered
            "interest_coverage_ratio": 2.0,  # Safe
        })
        
        assert checklist[0].status == KillSwitchStatus.TRIGGERED
        assert checklist[1].status == KillSwitchStatus.SAFE


# ============================================================================
# STORY 6.3: AUDIT BUNDLE TESTS
# ============================================================================

class TestEvidenceMapping:
    """Test EvidenceMapping model."""
    
    def test_mapping_creation(self):
        """Mapping created with required fields."""
        mapping = EvidenceMapping(
            claim_id="h1",
            claim_text="Revenue will grow",
            evidence_refs=["ref1", "ref2"],
            fact_ids=["f1"],
            confidence=0.8,
        )
        
        assert mapping.claim_id == "h1"
        assert len(mapping.evidence_refs) == 2


class TestAuditBundle:
    """Test AuditBundle model."""
    
    def test_bundle_creation(self):
        """Bundle created with required fields."""
        bundle = AuditBundle(
            run_id="test_run",
            facts_count=10,
            hypotheses_count=5,
            attacks_count=3,
            resolutions_count=2,
        )
        
        assert bundle.run_id == "test_run"
        assert bundle.facts_count == 10
    
    def test_summary(self):
        """Summary generated correctly."""
        bundle = AuditBundle(
            run_id="test_run",
            facts_count=10,
            hypotheses_count=5,
            attacks_count=3,
            resolutions_count=2,
        )
        
        summary = bundle.summary
        
        assert "test_run" in summary
        assert "Facts: 10" in summary


class TestAuditBundleGenerator:
    """Test AuditBundleGenerator class."""
    
    def test_generate_bundle(self):
        """Generate complete bundle."""
        generator = AuditBundleGenerator()
        
        facts = [make_fact("f1", "revenue", 1000)]
        hypotheses = [make_hypothesis("h1", "Test claim")]
        attacks = [make_attack("a1", "h1")]
        resolutions = [make_resolution("r1", ["a1"])]
        
        bundle = generator.generate(
            run_id="test_run",
            facts=facts,
            hypotheses=hypotheses,
            attacks=attacks,
            resolutions=resolutions,
        )
        
        assert bundle.run_id == "test_run"
        assert bundle.facts_count == 1
        assert bundle.hypotheses_count == 1
        assert bundle.attacks_count == 1
        assert bundle.resolutions_count == 1
    
    def test_evidence_map_built(self):
        """Evidence map includes hypotheses."""
        generator = AuditBundleGenerator()
        
        hypotheses = [make_hypothesis("h1", "Test claim")]
        
        bundle = generator.generate(
            run_id="test",
            hypotheses=hypotheses,
        )
        
        assert len(bundle.evidence_map) == 1
        assert bundle.evidence_map[0].claim_id == "h1"
    
    def test_timeline_built(self):
        """Timeline includes all event types."""
        generator = AuditBundleGenerator()
        
        bundle = generator.generate(
            run_id="test",
            facts=[make_fact()],
            hypotheses=[make_hypothesis()],
            attacks=[make_attack()],
            resolutions=[make_resolution()],
        )
        
        assert len(bundle.timeline) == 4
    
    def test_rule_triggers_included(self):
        """Rule triggers included in bundle."""
        generator = AuditBundleGenerator()
        
        overrides = [make_override_trace("CAP001")]
        
        bundle = generator.generate(
            run_id="test",
            overrides=overrides,
        )
        
        assert len(bundle.rule_triggers) == 1
        assert bundle.rule_triggers[0]["rule_id"] == "CAP001"


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestJudgeIntegration:
    """Integration tests for full judge flow."""
    
    def test_full_judge_flow(self):
        """Full flow from debate result to judge decision."""
        # Setup
        debate_result = make_debate_result(
            score=65.0,
            confidence=0.7,
            state=ConsensusState.WEIGHTED,
        )
        
        facts = {
            "debt_to_equity": 3.5,
            "quick_ratio": 0.6,
            "return_on_equity": 0.12,
        }
        
        # Build decision
        builder = JudgeDecisionBuilder(
            run_id="integration_test",
            debate_result=debate_result,
            facts=facts,
            unresolved_items=["a1"],
        )
        
        # Generate kill-switches
        ks_generator = KillSwitchGenerator()
        kill_switches = ks_generator.generate_checklist(facts)
        
        # Generate audit bundle
        audit_gen = AuditBundleGenerator()
        audit_bundle = audit_gen.generate(
            run_id="integration_test",
            facts=[make_fact()],
        )
        
        # Build final decision
        decision = builder.build_decision(
            kill_switches=kill_switches,
            audit_bundle=audit_bundle,
        )
        
        # Verify
        assert decision.run_id == "integration_test"
        assert decision.score == 65.0
        assert decision.conviction == ConvictionLevel.MEDIUM
        assert len(decision.kill_switches) > 0
        assert decision.audit_bundle is not None
    
    def test_imports_from_blackboard(self):
        """All judge exports accessible from blackboard."""
        from src.blackboard import (
            ConvictionLevel,
            UncertaintySource,
            KillSwitchStatus,
            KillSwitch,
            JudgeDecision,
            AuditBundle,
            JudgeDecisionBuilder,
            KillSwitchGenerator,
            AuditBundleGenerator,
        )
        
        assert ConvictionLevel.HIGH
        assert UncertaintySource.DATA_QUALITY
        assert KillSwitchStatus.TRIGGERED
        assert JudgeDecisionBuilder
        assert KillSwitchGenerator
        assert AuditBundleGenerator
