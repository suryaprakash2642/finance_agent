"""
Tests for Story 1.4: TTL/Staleness Policy

Comprehensive tests covering:
- Hypothesis TTL enforcement
- Fact staleness detection
- Safety valve triggering
- Event store TTL-aware queries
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
    # Enums
    LaneType,
    RoleType,
    HypothesisStatus,
    # Staleness
    ExpirationReason,
    ExpirationResult,
    StalenessReport,
    HypothesisTTLPolicy,
    StalenessChecker,
    filter_active_hypotheses,
    filter_fresh_facts,
    generate_staleness_report,
    # Safety valve
    SafetyValveTrigger,
    SafetyValveResult,
    SafetyValveEvaluator,
    check_safety_valve,
    # Event store
    InMemoryEventStore,
)


# ============================================================================
# TEST FIXTURES
# ============================================================================

def make_hypothesis(
    hypothesis_id: str,
    ttl_rounds: int = 3,
    version: int = 1,
    status: HypothesisStatus = HypothesisStatus.ACTIVE,
    run_id: str = "test_run",
) -> HypothesisEntry:
    """Create a test hypothesis entry."""
    return HypothesisEntry(
        envelope=BlackboardEnvelope(
            run_id=run_id,
            entry_id=f"entry_{hypothesis_id}",
            lane=LaneType.HYPOTHESES,
            version=version,
            timestamp=datetime.now(timezone.utc),
            created_by="test_analyst",
            role=RoleType.ANALYST_AGENT,
        ),
        payload=HypothesisPayload(
            hypothesis_id=hypothesis_id,
            agent_id="analyst_1",
            claim="Test claim",
            linked_facts=["fact_1"],
            confidence=0.8,
            evidence_refs=["ref_1"],
            ttl_rounds=ttl_rounds,
            status=status,
        ),
    )


def make_fact(
    fact_id: str,
    is_stale: bool = False,
    quality_score: float = 0.9,
    staleness_flags: list = None,
    anomaly_detected: bool = False,
    run_id: str = "test_run",
) -> FactEntry:
    """Create a test fact entry."""
    return FactEntry(
        envelope=BlackboardEnvelope(
            run_id=run_id,
            entry_id=f"entry_{fact_id}",
            lane=LaneType.FACTS,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by="test_engine",
            role=RoleType.DETERMINISTIC_ENGINE,
        ),
        payload=FactPayload(
            fact_id=fact_id,
            key="test_metric",
            value=1.5,
            unit="ratio",
            period="FY2023",
            source_engine="test_engine",
            data_quality=DataQuality(
                quality_score=quality_score,
                is_stale=is_stale,
                staleness_flags=staleness_flags or [],
                anomaly_detected=anomaly_detected,
            ),
        ),
    )


# ============================================================================
# HYPOTHESIS TTL POLICY TESTS
# ============================================================================

class TestHypothesisTTLPolicy:
    """Tests for HypothesisTTLPolicy class."""
    
    def test_hypothesis_active_within_ttl(self):
        """Hypothesis should be active within its TTL."""
        hypothesis = make_hypothesis("h1", ttl_rounds=3, version=1)
        policy = HypothesisTTLPolicy(current_round=2)
        
        result = policy.check(hypothesis)
        
        assert not result.is_expired
        assert result.reason is None
        assert "Active" in result.details
    
    def test_hypothesis_expires_after_ttl_rounds(self):
        """Hypothesis should expire after TTL rounds exceeded."""
        # Created in round 1, TTL=2, so expires after round 3
        hypothesis = make_hypothesis("h1", ttl_rounds=2, version=1)
        policy = HypothesisTTLPolicy(current_round=4)
        
        result = policy.check(hypothesis)
        
        assert result.is_expired
        assert result.reason == ExpirationReason.TTL_EXCEEDED
        assert "TTL exceeded" in result.details
    
    def test_hypothesis_active_on_exact_expiration_round(self):
        """Hypothesis should still be active on the exact expiration round."""
        # Created in round 1, TTL=2, expires after round 3
        hypothesis = make_hypothesis("h1", ttl_rounds=2, version=1)
        policy = HypothesisTTLPolicy(current_round=3)
        
        result = policy.check(hypothesis)
        
        assert not result.is_expired
    
    def test_hypothesis_expired_status_overrides_ttl(self):
        """Explicit EXPIRED status should override TTL check."""
        hypothesis = make_hypothesis(
            "h1", 
            ttl_rounds=10,  # Long TTL
            status=HypothesisStatus.EXPIRED,
        )
        policy = HypothesisTTLPolicy(current_round=1)
        
        result = policy.check(hypothesis)
        
        assert result.is_expired
        assert result.reason == ExpirationReason.STATUS_EXPIRED
    
    def test_hypothesis_archived_status_is_expired(self):
        """Archived hypotheses should be treated as expired."""
        hypothesis = make_hypothesis(
            "h1",
            ttl_rounds=10,
            status=HypothesisStatus.ARCHIVED,
        )
        policy = HypothesisTTLPolicy(current_round=1)
        
        result = policy.check(hypothesis)
        
        assert result.is_expired
        assert result.reason == ExpirationReason.STATUS_ARCHIVED
    
    def test_filter_active_returns_only_non_expired(self):
        """filter_active should return only non-expired hypotheses."""
        hypotheses = [
            make_hypothesis("h1", ttl_rounds=3, version=1),  # Active
            make_hypothesis("h2", ttl_rounds=1, version=1),  # Expired
            make_hypothesis("h3", ttl_rounds=5, version=1),  # Active
        ]
        policy = HypothesisTTLPolicy(current_round=3)
        
        active, expired = policy.filter_active(hypotheses)
        
        assert len(active) == 2
        assert len(expired) == 1
        assert expired[0].entry_id == "h2"
    
    def test_invalid_current_round_raises_error(self):
        """Creating policy with invalid round should raise error."""
        with pytest.raises(ValueError, match="current_round must be >= 1"):
            HypothesisTTLPolicy(current_round=0)


# ============================================================================
# STALENESS CHECKER TESTS
# ============================================================================

class TestStalenessChecker:
    """Tests for StalenessChecker class."""
    
    def test_fresh_fact_not_stale(self):
        """Non-stale fact with good quality should be fresh."""
        fact = make_fact("f1", is_stale=False, quality_score=0.9)
        checker = StalenessChecker(min_quality_score=0.5)
        
        result = checker.check(fact)
        
        assert not result.is_expired
        assert "Fresh" in result.details
    
    def test_stale_flag_marks_fact_stale(self):
        """Fact with is_stale=True should be stale."""
        fact = make_fact("f1", is_stale=True)
        checker = StalenessChecker()
        
        result = checker.check(fact)
        
        assert result.is_expired
        assert result.reason == ExpirationReason.DATA_STALE
    
    def test_low_quality_marks_fact_stale(self):
        """Fact below quality threshold should be stale."""
        fact = make_fact("f1", quality_score=0.3)
        checker = StalenessChecker(min_quality_score=0.5)
        
        result = checker.check(fact)
        
        assert result.is_expired
        assert result.reason == ExpirationReason.LOW_QUALITY
        assert "0.30" in result.details
    
    def test_benchmark_outdated_flag_triggers_staleness(self):
        """Benchmark outdated flag should mark as stale."""
        fact = make_fact("f1", staleness_flags=["benchmark_outdated"])
        checker = StalenessChecker()
        
        result = checker.check(fact)
        
        assert result.is_expired
        assert result.reason == ExpirationReason.BENCHMARK_OUTDATED
        assert "SAFETY VALVE" in result.details
    
    def test_anomaly_detected_marks_fact_stale(self):
        """Fact with anomaly should be marked stale."""
        fact = make_fact("f1", anomaly_detected=True)
        checker = StalenessChecker()
        
        result = checker.check(fact)
        
        assert result.is_expired
        assert result.reason == ExpirationReason.ANOMALY_DETECTED
    
    def test_filter_fresh_returns_only_non_stale(self):
        """filter_fresh should return only non-stale facts."""
        facts = [
            make_fact("f1", is_stale=False, quality_score=0.9),  # Fresh
            make_fact("f2", is_stale=True),  # Stale
            make_fact("f3", quality_score=0.2),  # Low quality
        ]
        checker = StalenessChecker(min_quality_score=0.5)
        
        fresh, stale = checker.filter_fresh(facts)
        
        assert len(fresh) == 1
        assert len(stale) == 2
        assert fresh[0].payload.fact_id == "f1"
    
    def test_invalid_quality_threshold_raises_error(self):
        """Invalid quality threshold should raise error."""
        with pytest.raises(ValueError):
            StalenessChecker(min_quality_score=1.5)


# ============================================================================
# STALENESS REPORT TESTS
# ============================================================================

class TestStalenessReport:
    """Tests for StalenessReport and generate_staleness_report."""
    
    def test_generate_report_counts_expired_and_active(self):
        """Report should correctly count expired and active entries."""
        hypotheses = [
            make_hypothesis("h1", ttl_rounds=3),
            make_hypothesis("h2", ttl_rounds=1),
        ]
        facts = [
            make_fact("f1", is_stale=False),
            make_fact("f2", is_stale=True),
        ]
        
        report = generate_staleness_report(
            run_id="test_run",
            current_round=3,
            hypotheses=hypotheses,
            facts=facts,
        )
        
        assert len(report.expired_hypotheses) == 1
        assert len(report.active_hypotheses) == 1
        assert len(report.stale_facts) == 1
        assert len(report.fresh_facts) == 1
    
    def test_report_triggers_safety_valve_for_stale_benchmark(self):
        """Stale benchmark should trigger safety valve in report."""
        facts = [
            make_fact("f1", staleness_flags=["benchmark_outdated"]),
        ]
        
        report = generate_staleness_report(
            run_id="test_run",
            current_round=1,
            hypotheses=[],
            facts=facts,
        )
        
        assert report.manual_review_required
        assert len(report.stale_benchmarks) == 1
        assert len(report.manual_review_reasons) > 0
    
    def test_report_has_stale_data_property(self):
        """has_stale_data should return True when stale data exists."""
        report = StalenessReport(run_id="test", current_round=1)
        assert not report.has_stale_data
        
        report.add_expired_hypothesis(ExpirationResult(
            entry_id="h1",
            is_expired=True,
            reason=ExpirationReason.TTL_EXCEEDED,
        ))
        assert report.has_stale_data
    
    def test_report_to_dict_serialization(self):
        """Report should serialize to dict properly."""
        report = StalenessReport(run_id="test", current_round=2)
        report.active_hypotheses.append("h1")
        report.fresh_facts.append("f1")
        
        data = report.to_dict()
        
        assert data["run_id"] == "test"
        assert data["current_round"] == 2
        assert data["active_hypotheses_count"] == 1
        assert data["fresh_facts_count"] == 1


# ============================================================================
# SAFETY VALVE TESTS
# ============================================================================

class TestSafetyValve:
    """Tests for SafetyValveEvaluator and check_safety_valve."""
    
    def test_stale_benchmark_triggers_safety_valve(self):
        """Stale benchmark should always trigger safety valve."""
        report = StalenessReport(run_id="test", current_round=1)
        report.stale_benchmarks.append(ExpirationResult(
            entry_id="benchmark_1",
            is_expired=True,
            reason=ExpirationReason.BENCHMARK_OUTDATED,
            details="Benchmark is outdated",
        ))
        
        result = check_safety_valve(report)
        
        assert result.manual_review_required
        assert SafetyValveTrigger.STALE_BENCHMARK.value in result.trigger_types
    
    def test_anomaly_triggers_safety_valve(self):
        """Anomaly in critical metric should trigger safety valve."""
        report = StalenessReport(run_id="test", current_round=1)
        report.stale_facts.append(ExpirationResult(
            entry_id="f1",
            is_expired=True,
            reason=ExpirationReason.ANOMALY_DETECTED,
            details="Anomaly detected",
        ))
        
        result = check_safety_valve(report)
        
        assert result.manual_review_required
        assert SafetyValveTrigger.ANOMALY_IN_CRITICAL_METRIC.value in result.trigger_types
    
    def test_high_expiration_rate_triggers_safety_valve(self):
        """High hypothesis expiration rate should trigger safety valve."""
        report = StalenessReport(run_id="test", current_round=1)
        # 3 expired, 1 active = 75% expiration rate
        for i in range(3):
            report.expired_hypotheses.append(ExpirationResult(
                entry_id=f"h{i}",
                is_expired=True,
                reason=ExpirationReason.TTL_EXCEEDED,
            ))
        report.active_hypotheses.append("h3")
        
        evaluator = SafetyValveEvaluator(expiration_rate_threshold=0.5)
        result = evaluator.evaluate(report)
        
        assert result.manual_review_required
        assert SafetyValveTrigger.HIGH_EXPIRATION_RATE.value in result.trigger_types
    
    def test_no_issues_no_trigger(self):
        """Clean report should not trigger safety valve."""
        report = StalenessReport(run_id="test", current_round=1)
        report.active_hypotheses.extend(["h1", "h2", "h3"])
        report.fresh_facts.extend(["f1", "f2"])
        
        result = check_safety_valve(report)
        
        assert not result.manual_review_required
        assert result.trigger_count == 0
    
    def test_safety_valve_result_serialization(self):
        """SafetyValveResult should serialize properly."""
        result = SafetyValveResult(run_id="test")
        data = result.to_dict()
        
        assert data["run_id"] == "test"
        assert data["manual_review_required"] == False
        assert data["trigger_count"] == 0


# ============================================================================
# EVENT STORE INTEGRATION TESTS
# ============================================================================

class TestEventStoreTTLIntegration:
    """Tests for TTL-aware methods in InMemoryEventStore."""
    
    @pytest.fixture
    def store_with_data(self):
        """Create store with test data."""
        store = InMemoryEventStore(enforce_acl=False)
        run_id = "test_run"
        
        # Add hypotheses with different TTLs
        store.append(make_hypothesis("h1", ttl_rounds=3, run_id=run_id))
        store.append(make_hypothesis("h2", ttl_rounds=1, run_id=run_id))
        store.append(make_hypothesis("h3", ttl_rounds=5, run_id=run_id))
        
        # Add facts with different quality
        store.append(make_fact("f1", is_stale=False, quality_score=0.9, run_id=run_id))
        store.append(make_fact("f2", is_stale=True, run_id=run_id))
        store.append(make_fact("f3", quality_score=0.3, run_id=run_id))
        
        return store, run_id
    
    def test_query_active_hypotheses_filters_expired(self, store_with_data):
        """query_active_hypotheses should filter out expired ones."""
        store, run_id = store_with_data
        
        # At round 3, h2 (ttl=1) should be expired
        active = store.query_active_hypotheses(run_id, current_round=3)
        
        assert len(active) == 2
        active_ids = [h.payload.hypothesis_id for h in active]
        assert "h1" in active_ids
        assert "h3" in active_ids
        assert "h2" not in active_ids
    
    def test_query_fresh_facts_filters_stale(self, store_with_data):
        """query_fresh_facts should filter out stale facts."""
        store, run_id = store_with_data
        
        fresh = store.query_fresh_facts(run_id, min_quality=0.5)
        
        assert len(fresh) == 1
        assert fresh[0].payload.fact_id == "f1"
    
    def test_get_staleness_report_comprehensive(self, store_with_data):
        """get_staleness_report should generate complete report."""
        store, run_id = store_with_data
        
        report = store.get_staleness_report(run_id, current_round=3)
        
        assert report.run_id == run_id
        assert report.current_round == 3
        assert len(report.expired_hypotheses) == 1
        assert len(report.active_hypotheses) == 2
        assert len(report.stale_facts) == 2
        assert len(report.fresh_facts) == 1


# ============================================================================
# CONVENIENCE FUNCTION TESTS
# ============================================================================

class TestConvenienceFunctions:
    """Tests for filter_active_hypotheses and filter_fresh_facts functions."""
    
    def test_filter_active_hypotheses_convenience(self):
        """filter_active_hypotheses should work as convenience function."""
        hypotheses = [
            make_hypothesis("h1", ttl_rounds=3),
            make_hypothesis("h2", ttl_rounds=1),
        ]
        
        active = filter_active_hypotheses(hypotheses, current_round=3)
        
        assert len(active) == 1
        assert active[0].payload.hypothesis_id == "h1"
    
    def test_filter_fresh_facts_convenience(self):
        """filter_fresh_facts should work as convenience function."""
        facts = [
            make_fact("f1", quality_score=0.9),
            make_fact("f2", quality_score=0.2),
        ]
        
        fresh = filter_fresh_facts(facts, min_quality=0.5)
        
        assert len(fresh) == 1
        assert fresh[0].payload.fact_id == "f1"


# ============================================================================
# EDGE CASES AND BOUNDARY CONDITIONS
# ============================================================================

class TestEdgeCases:
    """Edge cases and boundary condition tests."""
    
    def test_empty_hypothesis_list(self):
        """Filter should handle empty hypothesis list."""
        active = filter_active_hypotheses([], current_round=1)
        assert active == []
    
    def test_empty_facts_list(self):
        """Filter should handle empty facts list."""
        fresh = filter_fresh_facts([])
        assert fresh == []
    
    def test_hypothesis_with_zero_ttl(self):
        """Hypothesis with ttl_rounds=1 should expire after creation round."""
        hypothesis = make_hypothesis("h1", ttl_rounds=1, version=1)
        policy = HypothesisTTLPolicy(current_round=3)
        
        result = policy.check(hypothesis)
        
        assert result.is_expired
    
    def test_quality_score_none_is_fresh(self):
        """Fact with quality_score=None should be considered fresh."""
        fact = make_fact("f1", quality_score=None)
        # Override the quality score to None
        fact.payload.data_quality.quality_score = None
        
        checker = StalenessChecker(min_quality_score=0.5)
        result = checker.check(fact)
        
        assert not result.is_expired
    
    def test_multiple_staleness_flags_first_match_wins(self):
        """First matching staleness condition should be reported."""
        fact = make_fact(
            "f1",
            is_stale=True,  # This should match first
            staleness_flags=["benchmark_outdated"],
        )
        checker = StalenessChecker()
        
        result = checker.check(fact)
        
        assert result.reason == ExpirationReason.DATA_STALE  # is_stale checked first
