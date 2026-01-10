"""
Tests for EPIC 3: Hypothesis Governance + Lifecycle

Comprehensive tests covering:
- Story 3.1: Hypothesis Budgets + Min Confidence Gate
- Story 3.2: Hypothesis TTL / Expiry / Archival (extends existing)
- Story 3.3: Evidence Standard for Critical Claims
- Story 3.4: Evidence Reference Validator
"""

import pytest
from datetime import datetime, timezone

from src.blackboard import (
    # Models
    BlackboardEnvelope,
    HypothesisPayload,
    HypothesisEntry,
    FactPayload,
    FactEntry,
    DataQuality,
    # Constants
    LaneType,
    RoleType,
    HypothesisStatus,
    # Event Store
    InMemoryEventStore,
    # Governance
    HypothesisBudget,
    EvidenceStandard,
    BudgetCheckResult,
    EvidenceValidationResult,
    ReferenceValidationResult,
    HypothesisRouting,
    HypothesisBudgetEnforcer,
    EvidenceValidator,
    is_critical_claim,
    ReferenceValidator,
)


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def sample_envelope():
    """Create a sample envelope for hypotheses."""
    return BlackboardEnvelope(
        run_id="test_run",
        entry_id="hyp_001",
        lane=LaneType.HYPOTHESES,
        version=1,
        timestamp=datetime.now(timezone.utc),
        created_by="analyst_1",
        role=RoleType.ANALYST_AGENT,
    )


@pytest.fixture
def fact_envelope():
    """Create a sample envelope for facts."""
    return BlackboardEnvelope(
        run_id="test_run",
        entry_id="fact_001",
        lane=LaneType.FACTS,
        version=1,
        timestamp=datetime.now(timezone.utc),
        created_by="deterministic_engine",
        role=RoleType.DETERMINISTIC_ENGINE,
    )


def make_hypothesis(
    hypothesis_id: str,
    agent_id: str,
    confidence: float = 0.8,
    claim: str = "Test claim",
    linked_facts: list = None,
    evidence_refs: list = None,
    envelope: BlackboardEnvelope = None,
) -> HypothesisEntry:
    """Helper to create hypothesis entries."""
    if envelope is None:
        envelope = BlackboardEnvelope(
            run_id="test_run",
            entry_id=hypothesis_id,
            lane=LaneType.HYPOTHESES,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by=agent_id,
            role=RoleType.ANALYST_AGENT,
        )
    
    # Handle None vs empty list explicitly
    if linked_facts is None:
        linked_facts = ["fact_001"]
    if evidence_refs is None:
        evidence_refs = ["ref_001", "ref_002"]
    
    return HypothesisEntry(
        envelope=envelope,
        payload=HypothesisPayload(
            hypothesis_id=hypothesis_id,
            agent_id=agent_id,
            claim=claim,
            confidence=confidence,
            linked_facts=linked_facts,
            evidence_refs=evidence_refs,
            ttl_rounds=3,
            status=HypothesisStatus.ACTIVE,
        ),
    )


def make_fact(fact_id: str, run_id: str = "test_run") -> FactEntry:
    """Helper to create fact entries."""
    return FactEntry(
        envelope=BlackboardEnvelope(
            run_id=run_id,
            entry_id=fact_id,
            lane=LaneType.FACTS,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by="deterministic_engine",
            role=RoleType.DETERMINISTIC_ENGINE,
        ),
        payload=FactPayload(
            fact_id=fact_id,
            key="test_metric",
            value=100.0,
            unit="USD",
            period="2024Q4",
            source_engine="test_engine",
            data_quality=DataQuality(quality_score=0.9),
        ),
    )


# ============================================================================
# STORY 3.1: HYPOTHESIS BUDGET TESTS
# ============================================================================

class TestHypothesisBudget:
    """Tests for HypothesisBudget configuration model."""
    
    def test_default_budget(self):
        """Default budget should have expected values."""
        budget = HypothesisBudget()
        
        assert budget.max_hypotheses_per_agent == 5
        assert budget.min_confidence_threshold == 0.6
        assert budget.low_confidence_routing == HypothesisRouting.EVIDENCE_NEEDED
    
    def test_custom_budget(self):
        """Custom budget should override defaults."""
        budget = HypothesisBudget(
            max_hypotheses_per_agent=10,
            min_confidence_threshold=0.7,
        )
        
        assert budget.max_hypotheses_per_agent == 10
        assert budget.min_confidence_threshold == 0.7


class TestHypothesisBudgetEnforcer:
    """Tests for HypothesisBudgetEnforcer."""
    
    def test_budget_check_under_limit(self):
        """Agent under budget should be allowed."""
        enforcer = HypothesisBudgetEnforcer()
        
        existing = [
            make_hypothesis("hyp_1", "analyst_1"),
            make_hypothesis("hyp_2", "analyst_1"),
        ]
        
        result = enforcer.check_budget("analyst_1", existing)
        
        assert result.is_within_budget == True
        assert result.current_count == 2
        assert result.budget_remaining == 3
        assert result.routing == HypothesisRouting.ACCEPT
    
    def test_budget_check_at_limit(self):
        """Agent at budget limit should be rejected for more."""
        budget = HypothesisBudget(max_hypotheses_per_agent=3)
        enforcer = HypothesisBudgetEnforcer(budget=budget)
        
        existing = [
            make_hypothesis("hyp_1", "analyst_1"),
            make_hypothesis("hyp_2", "analyst_1"),
            make_hypothesis("hyp_3", "analyst_1"),
        ]
        
        result = enforcer.check_budget("analyst_1", existing)
        
        assert result.is_within_budget == False
        assert result.budget_remaining == 0
        assert result.routing == HypothesisRouting.REJECT
    
    def test_budget_per_agent(self):
        """Budget should be per-agent."""
        enforcer = HypothesisBudgetEnforcer()
        
        existing = [
            make_hypothesis("hyp_1", "analyst_1"),
            make_hypothesis("hyp_2", "analyst_2"),
            make_hypothesis("hyp_3", "analyst_1"),
        ]
        
        result_1 = enforcer.check_budget("analyst_1", existing)
        result_2 = enforcer.check_budget("analyst_2", existing)
        
        assert result_1.current_count == 2
        assert result_2.current_count == 1


class TestConfidenceGate:
    """Tests for confidence gate functionality."""
    
    def test_high_confidence_passes(self):
        """High confidence should pass gate."""
        enforcer = HypothesisBudgetEnforcer()
        hypothesis = make_hypothesis("hyp_1", "analyst_1", confidence=0.8)
        
        result = enforcer.check_confidence(hypothesis)
        
        assert result.passes_gate == True
        assert result.routing == HypothesisRouting.ACCEPT
    
    def test_low_confidence_routes_to_evidence(self):
        """Low confidence should route to evidence_needed."""
        enforcer = HypothesisBudgetEnforcer()
        hypothesis = make_hypothesis("hyp_1", "analyst_1", confidence=0.4)
        
        result = enforcer.check_confidence(hypothesis)
        
        assert result.passes_gate == False
        assert result.routing == HypothesisRouting.EVIDENCE_NEEDED
    
    def test_exactly_at_threshold(self):
        """Confidence at threshold should pass."""
        budget = HypothesisBudget(min_confidence_threshold=0.6)
        enforcer = HypothesisBudgetEnforcer(budget=budget)
        hypothesis = make_hypothesis("hyp_1", "analyst_1", confidence=0.6)
        
        result = enforcer.check_confidence(hypothesis)
        
        assert result.passes_gate == True
    
    def test_filter_by_confidence(self):
        """Should split hypotheses by confidence."""
        enforcer = HypothesisBudgetEnforcer()
        
        hypotheses = [
            make_hypothesis("hyp_1", "a1", confidence=0.9),
            make_hypothesis("hyp_2", "a1", confidence=0.3),
            make_hypothesis("hyp_3", "a1", confidence=0.7),
            make_hypothesis("hyp_4", "a1", confidence=0.5),
        ]
        
        accepted, needs_evidence = enforcer.filter_by_confidence(hypotheses)
        
        assert len(accepted) == 2  # 0.9, 0.7
        assert len(needs_evidence) == 2  # 0.3, 0.5


# ============================================================================
# STORY 3.3: EVIDENCE STANDARD TESTS
# ============================================================================

class TestCriticalClaimDetection:
    """Tests for critical claim detection."""
    
    def test_detect_red_flag(self):
        """Should detect 'red flag' as critical."""
        is_critical, matches = is_critical_claim(
            "This is a RED FLAG for the company"
        )
        
        assert is_critical == True
        assert "red flag" in matches
    
    def test_detect_fraud(self):
        """Should detect 'fraud' as critical."""
        is_critical, matches = is_critical_claim(
            "Evidence suggests potential fraud in reporting"
        )
        
        assert is_critical == True
        assert "fraud" in matches
    
    def test_detect_multiple_keywords(self):
        """Should detect multiple critical keywords."""
        is_critical, matches = is_critical_claim(
            "This is a CRITICAL issue with HIGH RISK and material weakness"
        )
        
        assert is_critical == True
        assert len(matches) >= 2
    
    def test_normal_claim_not_critical(self):
        """Normal claim should not be flagged as critical."""
        is_critical, matches = is_critical_claim(
            "The company's revenue increased by 10%"
        )
        
        assert is_critical == False
        assert len(matches) == 0
    
    def test_case_insensitive(self):
        """Detection should be case-insensitive."""
        is_critical, _ = is_critical_claim("FRAUD detected")
        assert is_critical == True
        
        is_critical, _ = is_critical_claim("fraud detected")
        assert is_critical == True


class TestEvidenceValidator:
    """Tests for EvidenceValidator."""
    
    def test_meets_standard(self):
        """Hypothesis with sufficient evidence should pass."""
        validator = EvidenceValidator()
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            evidence_refs=["ref_1", "ref_2", "ref_3"],
        )
        
        result = validator.validate(hypothesis)
        
        assert result.meets_standard == True
        assert result.routing == HypothesisRouting.ACCEPT
    
    def test_critical_claim_needs_more_evidence(self):
        """Critical claim should require more evidence."""
        validator = EvidenceValidator()
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            claim="This is a critical RED FLAG issue",
            evidence_refs=["ref_1", "ref_2"],  # Only 2, need 3
        )
        
        result = validator.validate(hypothesis)
        
        assert result.is_critical_claim == True
        assert result.meets_standard == False
        assert result.routing == HypothesisRouting.A1_TRIGGER
    
    def test_critical_with_sufficient_evidence(self):
        """Critical claim with enough evidence should pass."""
        validator = EvidenceValidator()
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            claim="This is a critical RED FLAG issue",
            evidence_refs=["ref_1", "ref_2", "ref_3", "ref_4"],
        )
        
        result = validator.validate(hypothesis)
        
        assert result.is_critical_claim == True
        assert result.meets_standard == True
        assert result.routing == HypothesisRouting.ACCEPT
    
    def test_insufficient_evidence_non_critical(self):
        """Non-critical with insufficient evidence routes to evidence_needed."""
        standard = EvidenceStandard(min_evidence_refs=3)
        validator = EvidenceValidator(standard=standard)
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            claim="Normal observation about metrics",
            evidence_refs=["ref_1"],
        )
        
        result = validator.validate(hypothesis)
        
        assert result.meets_standard == False
        assert result.routing == HypothesisRouting.EVIDENCE_NEEDED


# ============================================================================
# STORY 3.4: REFERENCE VALIDATOR TESTS
# ============================================================================

class TestReferenceValidator:
    """Tests for ReferenceValidator."""
    
    @pytest.fixture
    def store_with_facts(self):
        """Create store with some facts."""
        store = InMemoryEventStore(enforce_acl=False)
        
        # Add facts
        store.append(make_fact("fact_001", "test_run"))
        store.append(make_fact("fact_002", "test_run"))
        store.append(make_fact("fact_003", "test_run"))
        
        return store
    
    def test_valid_references(self, store_with_facts):
        """Hypothesis with valid fact refs should pass."""
        validator = ReferenceValidator(store_with_facts)
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            linked_facts=["fact_001", "fact_002"],
        )
        
        result = validator.validate(hypothesis, "test_run")
        
        assert result.linked_facts_valid == True
        assert result.is_orphan == False
        assert result.can_enter_debate == True
    
    def test_orphan_hypothesis(self, store_with_facts):
        """Hypothesis with missing fact refs should be orphan."""
        validator = ReferenceValidator(store_with_facts)
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            linked_facts=["fact_999"],  # Doesn't exist
        )
        
        result = validator.validate(hypothesis, "test_run")
        
        assert result.linked_facts_valid == False
        assert result.is_orphan == True
        assert result.can_enter_debate == False
        assert "fact_999" in result.missing_fact_ids
    
    def test_mixed_valid_invalid_refs(self, store_with_facts):
        """Some valid, some invalid refs should flag as orphan."""
        validator = ReferenceValidator(store_with_facts)
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            linked_facts=["fact_001", "fact_999"],
        )
        
        result = validator.validate(hypothesis, "test_run")
        
        assert result.linked_facts_valid == False
        assert result.is_orphan == True
        assert "fact_999" in result.missing_fact_ids
        assert "fact_001" not in result.missing_fact_ids
    
    def test_filter_valid_for_debate(self, store_with_facts):
        """Should filter out orphans for debate."""
        validator = ReferenceValidator(store_with_facts)
        
        hypotheses = [
            make_hypothesis("hyp_1", "a1", linked_facts=["fact_001"]),
            make_hypothesis("hyp_2", "a1", linked_facts=["fact_999"]),
            make_hypothesis("hyp_3", "a1", linked_facts=["fact_002"]),
        ]
        
        valid, blocked = validator.filter_valid_for_debate(hypotheses, "test_run")
        
        assert len(valid) == 2
        assert len(blocked) == 1
        assert "hyp_2" in blocked
    
    def test_filter_valid_for_judge(self, store_with_facts):
        """Should filter for judge (requires evidence refs too)."""
        validator = ReferenceValidator(store_with_facts)
        
        hypotheses = [
            make_hypothesis("hyp_1", "a1", linked_facts=["fact_001"], evidence_refs=["ref"]),
            make_hypothesis("hyp_2", "a1", linked_facts=["fact_002"], evidence_refs=[]),
        ]
        
        valid, blocked = validator.filter_valid_for_judge(hypotheses, "test_run")
        
        assert len(valid) == 1
        assert "hyp_2" in blocked


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestGovernanceIntegration:
    """End-to-end integration tests."""
    
    def test_full_validation_pipeline(self):
        """Test complete governance validation."""
        store = InMemoryEventStore(enforce_acl=False)
        store.append(make_fact("fact_001", "test_run"))
        
        # Create hypothesis
        hypothesis = make_hypothesis(
            "hyp_1", "analyst_1",
            confidence=0.85,
            claim="Revenue increased significantly",
            linked_facts=["fact_001"],
            evidence_refs=["ref_1", "ref_2"],
        )
        
        # Run all validators
        budget_enforcer = HypothesisBudgetEnforcer()
        evidence_validator = EvidenceValidator()
        reference_validator = ReferenceValidator(store)
        
        budget_result = budget_enforcer.check_budget("analyst_1", [])
        confidence_result = budget_enforcer.check_confidence(hypothesis)
        evidence_result = evidence_validator.validate(hypothesis)
        reference_result = reference_validator.validate(hypothesis, "test_run")
        
        # All should pass
        assert budget_result.is_within_budget == True
        assert confidence_result.passes_gate == True
        assert evidence_result.meets_standard == True
        assert reference_result.can_enter_judge == True
    
    def test_import_from_blackboard(self):
        """Should be importable from main blackboard module."""
        from src.blackboard import (
            HypothesisBudget,
            HypothesisBudgetEnforcer,
            EvidenceValidator,
            ReferenceValidator,
            HypothesisRouting,
        )
        
        budget = HypothesisBudget()
        enforcer = HypothesisBudgetEnforcer(budget)
        
        assert enforcer.config.max_hypotheses_per_agent == 5
