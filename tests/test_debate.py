"""
Test Suite for EPIC 4: Adversarial Loop (Debate, Termination, Consensus)

Stories:
- 4.1: Debate Orchestrator (State Machine)
- 4.2: Termination Policy Implementation (A3)
- 4.3: Convergence + Debate Quality Metrics
- 4.4: Consensus Scoring Under Disagreement (A2)
- 4.5: Manual Review Packet Assembly (A1)
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock

from src.blackboard import (
    # Enums
    DebateState,
    TerminationReason,
    ManualReviewTriggerType,
    ConsensusState,
    LaneType,
    RoleType,
    DataQuality,
    # Models
    DebateRound,
    DebateMetrics,
    DebateResult,
    TerminationPolicy,
    ConsensusConfig,
    ManualReviewTrigger,
    ManualReviewPacket,
    HypothesisPayload,
    FactPayload,
    BlackboardEnvelope,
    # Classes
    DebateOrchestrator,
    TerminationChecker,
    DebateMetricsCalculator,
    ConsensusScorer,
    ManualReviewPacketAssembler,
)
from src.blackboard.models import HypothesisEntry, FactEntry, AttackEntry, ResolutionEntry, AttackPayload, ResolutionPayload


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def termination_policy():
    """Default A3 termination policy."""
    return TerminationPolicy()


@pytest.fixture
def consensus_config():
    """Default A2 consensus config."""
    return ConsensusConfig()


import uuid

def make_envelope(lane: LaneType = LaneType.HYPOTHESES, role: RoleType = RoleType.ANALYST_AGENT) -> BlackboardEnvelope:
    """Create a test envelope."""
    return BlackboardEnvelope(
        entry_id=str(uuid.uuid4()),
        run_id="test_run",
        timestamp=datetime.now(timezone.utc),
        version=1,
        lane=lane,
        created_by="test",
        role=role,
    )


def make_hypothesis(
    hypothesis_id: str = "h1",
    claim: str = "Test claim",
    confidence: float = 0.8,
    evidence_refs: list = None,
) -> HypothesisEntry:
    """Create a test hypothesis."""
    return HypothesisEntry(
        envelope=make_envelope(LaneType.HYPOTHESES),
        payload=HypothesisPayload(
            hypothesis_id=hypothesis_id,
            agent_id="analyst_1",
            claim=claim,
            linked_facts=["f1"],
            confidence=confidence,
            evidence_refs=evidence_refs or ["evidence_1", "evidence_2"],
            ttl_rounds=3,
        ),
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


def make_attack(attack_id: str = "a1", target: str = "h1") -> AttackEntry:
    """Create a test attack."""
    return AttackEntry(
        envelope=make_envelope(LaneType.ATTACKS, RoleType.CRITIC_AGENT),
        payload=AttackPayload(
            attack_id=attack_id,
            critic_id="critic_1",
            target_hypothesis_id=target,
            contradiction_type="evidence_mismatch",
            severity="MEDIUM",
            evidence_refs=["evidence_3"],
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
            rationale="Resolution rationale",
            convergence_score=0.8,
            debate_quality=0.75,
        ),
    )


def make_debate_round(
    round_number: int,
    analyst_score: float,
    critic_score: float,
    convergence: float = 0.5,
) -> DebateRound:
    """Create a test debate round."""
    gap = abs(analyst_score - critic_score)
    return DebateRound(
        round_number=round_number,
        analyst_score=analyst_score,
        analyst_confidence=0.8,
        critic_score=critic_score,
        critic_confidence=0.75,
        gap=gap,
        convergence_score=convergence,
        resolution_summary=f"Round {round_number} resolution",
    )


# ============================================================================
# STORY 4.1: DEBATE ORCHESTRATOR TESTS
# ============================================================================

class TestDebateState:
    """Test DebateState enum."""
    
    def test_all_states_defined(self):
        """All required states exist."""
        assert DebateState.INITIALIZING
        assert DebateState.ANALYST_TURN
        assert DebateState.CRITIC_TURN
        assert DebateState.MEDIATOR_TURN
        assert DebateState.CONVERGED
        assert DebateState.STAGNATED
        assert DebateState.TERMINATED


class TestDebateRound:
    """Test DebateRound model."""
    
    def test_round_creation(self):
        """Round created with required fields."""
        round = DebateRound(round_number=1)
        assert round.round_number == 1
        assert round.analyst_score is None
        assert round.critic_score is None
    
    def test_gap_calculation(self):
        """Gap calculated correctly."""
        round = DebateRound(
            round_number=1,
            analyst_score=75.0,
            critic_score=50.0,
        )
        assert round.calculate_gap() == 25.0
    
    def test_gap_calculation_no_scores(self):
        """Gap is 0 when scores missing."""
        round = DebateRound(round_number=1)
        assert round.calculate_gap() == 0.0


class TestDebateOrchestrator:
    """Test DebateOrchestrator state machine."""
    
    def test_initial_state(self):
        """Orchestrator starts in INITIALIZING."""
        orchestrator = DebateOrchestrator()
        assert orchestrator.state == DebateState.INITIALIZING
    
    def test_start_debate(self):
        """Start transitions to ANALYST_TURN."""
        orchestrator = DebateOrchestrator()
        state = orchestrator.start_debate("run_123")
        assert state == DebateState.ANALYST_TURN
    
    def test_full_round_flow(self):
        """Full round: Analyst → Critic → Mediator."""
        orchestrator = DebateOrchestrator()
        orchestrator.start_debate("run_123")
        
        # Analyst turn
        round = orchestrator.record_analyst_score(1, 75.0, 0.8)
        assert orchestrator.state == DebateState.CRITIC_TURN
        assert round.analyst_score == 75.0
        
        # Critic turn
        round = orchestrator.record_critic_score(1, 60.0, 0.75)
        assert orchestrator.state == DebateState.MEDIATOR_TURN
        assert round.critic_score == 60.0
        assert round.gap == 15.0
        
        # Mediator turn
        round = orchestrator.record_resolution(1, 0.6, "Partial agreement")
        assert round.convergence_score == 0.6
    
    def test_run_round_convenience(self):
        """run_round executes full round."""
        orchestrator = DebateOrchestrator()
        orchestrator.start_debate("run_123")
        
        round, terminated, reason = orchestrator.run_round(
            round_number=1,
            analyst_score=75.0,
            analyst_confidence=0.8,
            critic_score=60.0,
            critic_confidence=0.75,
            convergence_score=0.6,
            resolution_summary="Round 1 complete",
        )
        
        assert round.round_number == 1
        assert round.gap == 15.0
        assert not terminated  # First round doesn't terminate
    
    def test_invalid_transition_rejected(self):
        """Invalid state transitions raise error."""
        orchestrator = DebateOrchestrator()
        orchestrator.start_debate("run_123")
        
        # Try to record critic before analyst
        with pytest.raises(ValueError, match="Not critic's turn"):
            orchestrator.record_critic_score(1, 60.0, 0.7)


# ============================================================================
# STORY 4.2: TERMINATION POLICY TESTS
# ============================================================================

class TestTerminationPolicy:
    """Test TerminationPolicy model."""
    
    def test_default_values(self):
        """A3 defaults applied."""
        policy = TerminationPolicy()
        assert policy.max_rounds == 3
        assert policy.timeout_seconds == 30.0
        assert policy.convergence_threshold == 0.85
    
    def test_custom_values(self):
        """Custom values accepted."""
        policy = TerminationPolicy(max_rounds=5, timeout_seconds=60.0)
        assert policy.max_rounds == 5
        assert policy.timeout_seconds == 60.0


class TestTerminationChecker:
    """Test TerminationChecker class."""
    
    def test_check_max_rounds(self, termination_policy):
        """Max rounds detected."""
        checker = TerminationChecker(termination_policy)
        
        assert not checker.check_max_rounds(1)
        assert not checker.check_max_rounds(2)
        assert checker.check_max_rounds(3)
    
    def test_check_timeout(self, termination_policy):
        """Timeout detected."""
        checker = TerminationChecker(termination_policy)
        
        # Within timeout
        recent = datetime.now(timezone.utc)
        assert not checker.check_timeout(recent)
        
        # Past timeout
        old = datetime.now(timezone.utc) - timedelta(seconds=35)
        assert checker.check_timeout(old)
    
    def test_check_convergence(self, termination_policy):
        """Convergence detected."""
        checker = TerminationChecker(termination_policy)
        
        # Below threshold
        assert not checker.check_convergence(0.5, 0.6)
        
        # Above threshold (both conditions)
        assert checker.check_convergence(0.9, 0.8)
        
        # Convergence high but confidence low
        assert not checker.check_convergence(0.9, 0.5)
    
    def test_check_stagnation(self, termination_policy):
        """Stagnation detected."""
        checker = TerminationChecker(termination_policy)
        
        # Not enough rounds
        rounds = [make_debate_round(1, 75, 40)]
        assert not checker.check_stagnation(rounds)
        
        # Gap decreasing (not stagnant)
        rounds = [
            make_debate_round(1, 75, 40),  # gap = 35
            make_debate_round(2, 70, 50),  # gap = 20
        ]
        assert not checker.check_stagnation(rounds)
        
        # Gap stable (stagnant)
        rounds = [
            make_debate_round(1, 75, 45),  # gap = 30
            make_debate_round(2, 74, 44),  # gap = 30
        ]
        assert checker.check_stagnation(rounds)
    
    def test_check_all_max_rounds(self, termination_policy):
        """check_all returns MAX_ROUNDS_REACHED."""
        checker = TerminationChecker(termination_policy)
        
        rounds = [
            make_debate_round(1, 75, 50),
            make_debate_round(2, 70, 55),
            make_debate_round(3, 68, 58),
        ]
        start = datetime.now(timezone.utc)
        
        should_stop, reason = checker.check_all(rounds, start)
        assert should_stop
        assert reason == TerminationReason.MAX_ROUNDS_REACHED
    
    def test_check_all_stagnation(self, termination_policy):
        """check_all returns STAGNATION_DETECTED."""
        checker = TerminationChecker(termination_policy)
        
        # Only 2 rounds but stagnant
        rounds = [
            make_debate_round(1, 75, 45),  # gap = 30
            make_debate_round(2, 74, 44),  # gap = 30
        ]
        start = datetime.now(timezone.utc)
        
        should_stop, reason = checker.check_all(rounds, start)
        assert should_stop
        assert reason == TerminationReason.STAGNATION_DETECTED


# ============================================================================
# STORY 4.3: CONVERGENCE + DEBATE QUALITY TESTS
# ============================================================================

class TestDebateMetrics:
    """Test DebateMetrics model."""
    
    def test_metrics_creation(self):
        """Metrics created with required fields."""
        metrics = DebateMetrics(
            convergence_score=0.7,
            debate_quality=0.8,
            trajectory=[35, 20, 10],
            total_rounds=3,
        )
        assert metrics.convergence_score == 0.7
        assert metrics.trajectory == [35, 20, 10]


class TestDebateMetricsCalculator:
    """Test DebateMetricsCalculator class."""
    
    def test_convergence_calculation(self):
        """Convergence score calculated from gap reduction."""
        calculator = DebateMetricsCalculator()
        
        # Gap reduces from 40 to 10 = 75% reduction
        rounds = [
            make_debate_round(1, 70, 30),  # gap = 40
            make_debate_round(2, 60, 40),  # gap = 20
            make_debate_round(3, 55, 45),  # gap = 10
        ]
        
        convergence = calculator.calculate_convergence(rounds)
        assert convergence == 0.75  # 1 - (10/40)
    
    def test_convergence_no_gap_reduction(self):
        """Convergence is 0 when gap increases."""
        calculator = DebateMetricsCalculator()
        
        rounds = [
            make_debate_round(1, 60, 50),  # gap = 10
            make_debate_round(2, 70, 30),  # gap = 40
        ]
        
        convergence = calculator.calculate_convergence(rounds)
        assert convergence == 0.0  # Clamped to 0
    
    def test_build_trajectory(self):
        """Trajectory built from round gaps."""
        calculator = DebateMetricsCalculator()
        
        rounds = [
            make_debate_round(1, 75, 30),  # gap = 45
            make_debate_round(2, 66, 34),  # gap = 32
            make_debate_round(3, 60, 30),  # gap = 30
        ]
        
        trajectory = calculator.build_trajectory(rounds)
        assert trajectory == [45, 32, 30]
    
    def test_debate_quality_with_evidence(self):
        """Quality calculated from evidence density."""
        calculator = DebateMetricsCalculator()
        
        hypotheses = [
            make_hypothesis("h1", evidence_refs=["e1", "e2", "e3"]),
            make_hypothesis("h2", evidence_refs=["e4", "e5"]),
        ]
        attacks = [make_attack("a1", "h1")]
        resolutions = [make_resolution("r1", ["a1"])]
        
        rounds = [make_debate_round(1, 60, 50)]
        
        metrics = calculator.calculate(rounds, hypotheses, attacks, resolutions)
        
        assert metrics.convergence_score >= 0
        assert metrics.debate_quality > 0
        assert metrics.attack_coverage == 0.5  # 1/2 hypotheses attacked
        assert metrics.resolution_rate == 1.0  # 1/1 attacks resolved


# ============================================================================
# STORY 4.4: CONSENSUS SCORING TESTS
# ============================================================================

class TestConsensusConfig:
    """Test ConsensusConfig model."""
    
    def test_default_thresholds(self):
        """A2 default thresholds."""
        config = ConsensusConfig()
        assert config.consensus_gap_threshold == 10.0
        assert config.weighted_gap_threshold == 30.0


class TestConsensusScorer:
    """Test ConsensusScorer class."""
    
    def test_determine_state_consensus(self, consensus_config):
        """Gap < 10 = CONSENSUS."""
        scorer = ConsensusScorer(consensus_config)
        
        state = scorer.determine_state(75.0, 70.0)  # gap = 5
        assert state == ConsensusState.CONSENSUS
    
    def test_determine_state_weighted(self, consensus_config):
        """Gap 10-30 = WEIGHTED."""
        scorer = ConsensusScorer(consensus_config)
        
        state = scorer.determine_state(75.0, 55.0)  # gap = 20
        assert state == ConsensusState.WEIGHTED
    
    def test_determine_state_unresolved(self, consensus_config):
        """Gap > 30 = UNRESOLVED."""
        scorer = ConsensusScorer(consensus_config)
        
        state = scorer.determine_state(80.0, 40.0)  # gap = 40
        assert state == ConsensusState.UNRESOLVED
    
    def test_final_score_consensus(self, consensus_config):
        """CONSENSUS uses average."""
        scorer = ConsensusScorer(consensus_config)
        
        score = scorer.calculate_final_score(
            70.0, 0.8,  # analyst
            72.0, 0.75,  # critic
            ConsensusState.CONSENSUS,
        )
        assert score == 71.0  # (70 + 72) / 2
    
    def test_final_score_unresolved(self, consensus_config):
        """UNRESOLVED uses lower score with penalty."""
        scorer = ConsensusScorer(consensus_config)
        
        score = scorer.calculate_final_score(
            80.0, 0.8,  # analyst
            40.0, 0.7,  # critic
            ConsensusState.UNRESOLVED,
        )
        # Lower score (40) - penalty (5) = 35
        assert score == 35.0
    
    def test_manual_review_trigger(self, consensus_config):
        """UNRESOLVED triggers manual review."""
        scorer = ConsensusScorer(consensus_config)
        
        # Unresolved = always triggers
        assert scorer.check_manual_review_trigger(ConsensusState.UNRESOLVED, 35)
        
        # Consensus = never triggers
        assert not scorer.check_manual_review_trigger(ConsensusState.CONSENSUS, 5)
    
    def test_score_all(self, consensus_config):
        """score_all returns all A2 outputs."""
        scorer = ConsensusScorer(consensus_config)
        
        state, score, confidence, manual_review = scorer.score_all(
            75.0, 0.8,  # analyst
            55.0, 0.7,  # critic (gap = 20 = WEIGHTED)
            0.6,  # convergence
        )
        
        assert state == ConsensusState.WEIGHTED
        assert 55 < score < 75  # Weighted average
        assert 0 < confidence < 1
        assert not manual_review  # WEIGHTED doesn't trigger


# ============================================================================
# STORY 4.5: MANUAL REVIEW PACKET TESTS
# ============================================================================

class TestManualReviewTrigger:
    """Test ManualReviewTrigger model."""
    
    def test_trigger_creation(self):
        """Trigger created with required fields."""
        trigger = ManualReviewTrigger(
            trigger_type=ManualReviewTriggerType.GAP,
            reason="Gap exceeds threshold",
            threshold=30.0,
            actual_value=35.0,
        )
        assert trigger.trigger_type == ManualReviewTriggerType.GAP
        assert trigger.actual_value == 35.0


class TestManualReviewPacketAssembler:
    """Test ManualReviewPacketAssembler class."""
    
    def test_gap_trigger_fires(self):
        """Gap trigger fires when threshold exceeded."""
        assembler = ManualReviewPacketAssembler()
        
        # Gap > 30 after 3 rounds
        trigger = assembler.collect_gap_trigger(35.0, 3)
        
        assert trigger is not None
        assert trigger.trigger_type == ManualReviewTriggerType.GAP
        assert trigger.actual_value == 35.0
    
    def test_gap_trigger_not_fires_early(self):
        """Gap trigger doesn't fire before max rounds."""
        assembler = ManualReviewPacketAssembler()
        
        # Gap > 30 but only 2 rounds
        trigger = assembler.collect_gap_trigger(35.0, 2)
        assert trigger is None
    
    def test_evidence_trigger_fires(self):
        """Evidence trigger fires for critical claims."""
        assembler = ManualReviewPacketAssembler()
        
        hypotheses = [
            make_hypothesis("h1", claim="Critical fraud detected", evidence_refs=["e1"]),
            make_hypothesis("h2", claim="Normal observation", evidence_refs=["e1", "e2"]),
        ]
        
        triggers = assembler.collect_evidence_triggers(hypotheses)
        
        assert len(triggers) == 1
        assert triggers[0].trigger_type == ManualReviewTriggerType.EVIDENCE
    
    def test_anomaly_trigger_fires(self):
        """Anomaly trigger fires for > 3σ deviation."""
        assembler = ManualReviewPacketAssembler()
        
        facts = [make_fact("f1", "revenue", 1000.0)]
        
        # Mean = 500, std = 100 → value 1000 = 5σ
        triggers = assembler.collect_anomaly_triggers(
            facts,
            benchmark_means={"revenue": 500.0},
            benchmark_stds={"revenue": 100.0},
        )
        
        assert len(triggers) == 1
        assert triggers[0].trigger_type == ManualReviewTriggerType.ANOMALY
        assert triggers[0].actual_value == 5.0  # z-score
    
    def test_packet_assembly(self):
        """Packet assembled with all components."""
        assembler = ManualReviewPacketAssembler()
        
        triggers = [
            ManualReviewTrigger(
                trigger_type=ManualReviewTriggerType.GAP,
                reason="Gap exceeded",
                threshold=30.0,
                actual_value=35.0,
            ),
        ]
        
        packet = assembler.assemble_packet("run_123", triggers)
        
        assert packet.run_id == "run_123"
        assert packet.trigger_count == 1
        assert "gap" in packet.trigger_types
        assert packet.what_happened != ""
        assert packet.recommendation != ""
    
    def test_severity_determination(self):
        """Severity based on trigger types."""
        assembler = ManualReviewPacketAssembler()
        
        # Multiple types = high
        multiple = [
            ManualReviewTrigger(
                trigger_type=ManualReviewTriggerType.GAP,
                reason="Gap",
            ),
            ManualReviewTrigger(
                trigger_type=ManualReviewTriggerType.EVIDENCE,
                reason="Evidence",
            ),
        ]
        packet = assembler.assemble_packet("run_1", multiple)
        assert packet.severity == "high"


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestDebateIntegration:
    """Integration tests for full debate flow."""
    
    def test_full_debate_to_termination(self):
        """Full debate runs to max rounds."""
        orchestrator = DebateOrchestrator()
        orchestrator.start_debate("run_123")
        
        # Run 3 rounds with decreasing gap
        for i in range(1, 4):
            gap_reduction = i * 5
            round, terminated, reason = orchestrator.run_round(
                round_number=i,
                analyst_score=70 - gap_reduction,
                analyst_confidence=0.8,
                critic_score=50 + gap_reduction,
                critic_confidence=0.75,
                convergence_score=0.3 + (i * 0.2),
                resolution_summary=f"Round {i}",
            )
            
            if i < 3:
                assert not terminated
        
        assert terminated
        assert reason == TerminationReason.MAX_ROUNDS_REACHED
    
    def test_debate_result_building(self):
        """DebateResult built correctly."""
        orchestrator = DebateOrchestrator()
        orchestrator.start_debate("run_123")
        
        # Use gaps that decrease significantly to avoid stagnation
        # Round 1: 70-50=20, Round 2: 65-55=10, Round 3: 62-58=4
        _, terminated, reason = orchestrator.run_round(1, 70, 0.8, 50, 0.75, 0.5, "Round 1")
        _, terminated, reason = orchestrator.run_round(2, 65, 0.8, 55, 0.75, 0.7, "Round 2")
        _, terminated, reason = orchestrator.run_round(3, 62, 0.8, 58, 0.75, 0.9, "Round 3")
        
        result = orchestrator.build_result("run_123", reason)
        
        assert result.run_id == "run_123"
        assert len(result.rounds) == 3
        assert result.metrics.trajectory == [20, 10, 4]
        assert result.consensus_state == ConsensusState.CONSENSUS  # gap = 4
        assert not result.manual_review_required
    
    def test_imports_from_blackboard(self):
        """All debate exports accessible from blackboard."""
        from src.blackboard import (
            DebateState,
            TerminationReason,
            DebateOrchestrator,
            TerminationChecker,
            DebateMetricsCalculator,
            ConsensusScorer,
            ManualReviewPacketAssembler,
        )
        
        assert DebateState.INITIALIZING
        assert TerminationReason.MAX_ROUNDS_REACHED
        assert DebateOrchestrator
        assert TerminationChecker
        assert DebateMetricsCalculator
        assert ConsensusScorer
        assert ManualReviewPacketAssembler
