"""
Test Suite for EPIC 5: Forensic Overrides (Correlation Engine + Rulebook)

Stories:
- 5.1: Correlation Rule DSL + Precedence
- 5.2: Correlation Rulebook v1 (10-15 rules)
- 5.3: Override Traceability Standard
"""

import pytest
from datetime import datetime, timezone

from src.blackboard import (
    # Enums
    RuleSeverity,
    RuleAction,
    ConditionOperator,
    # Models
    RuleCondition,
    CorrelationRule,
    OverrideTrace,
    CorrelationResult,
    # Classes
    CorrelationEngine,
    OverrideTracer,
    # Rulebook
    V1_RULEBOOK,
    get_rulebook,
)


# ============================================================================
# STORY 5.1: RULE DSL TESTS
# ============================================================================

class TestConditionOperator:
    """Test condition operators."""
    
    def test_all_operators_defined(self):
        """All required operators exist."""
        assert ConditionOperator.GT
        assert ConditionOperator.GTE
        assert ConditionOperator.LT
        assert ConditionOperator.LTE
        assert ConditionOperator.EQ
        assert ConditionOperator.BETWEEN
        assert ConditionOperator.EXISTS
        assert ConditionOperator.TRUE


class TestRuleCondition:
    """Test RuleCondition model."""
    
    def test_gt_operator(self):
        """Greater than comparison."""
        cond = RuleCondition(
            fact_key="debt_to_equity",
            operator=ConditionOperator.GT,
            threshold=3.0,
        )
        
        assert cond.evaluate({"debt_to_equity": 4.0}) is True
        assert cond.evaluate({"debt_to_equity": 3.0}) is False
        assert cond.evaluate({"debt_to_equity": 2.0}) is False
    
    def test_lt_operator(self):
        """Less than comparison."""
        cond = RuleCondition(
            fact_key="interest_coverage",
            operator=ConditionOperator.LT,
            threshold=1.5,
        )
        
        assert cond.evaluate({"interest_coverage": 1.0}) is True
        assert cond.evaluate({"interest_coverage": 1.5}) is False
        assert cond.evaluate({"interest_coverage": 2.0}) is False
    
    def test_between_operator(self):
        """Between range comparison."""
        cond = RuleCondition(
            fact_key="current_ratio",
            operator=ConditionOperator.BETWEEN,
            threshold=1.0,
            threshold_upper=2.0,
        )
        
        assert cond.evaluate({"current_ratio": 1.5}) is True
        assert cond.evaluate({"current_ratio": 1.0}) is True  # Inclusive
        assert cond.evaluate({"current_ratio": 2.0}) is True  # Inclusive
        assert cond.evaluate({"current_ratio": 0.5}) is False
        assert cond.evaluate({"current_ratio": 2.5}) is False
    
    def test_exists_operator(self):
        """Fact existence check."""
        cond = RuleCondition(
            fact_key="going_concern_flag",
            operator=ConditionOperator.EXISTS,
        )
        
        assert cond.evaluate({"going_concern_flag": True}) is True
        assert cond.evaluate({"other_key": True}) is False
    
    def test_true_operator(self):
        """Boolean true check."""
        cond = RuleCondition(
            fact_key="audit_qualified",
            operator=ConditionOperator.TRUE,
        )
        
        assert cond.evaluate({"audit_qualified": True}) is True
        assert cond.evaluate({"audit_qualified": False}) is False
    
    def test_missing_fact_returns_false(self):
        """Missing fact key returns False."""
        cond = RuleCondition(
            fact_key="missing_key",
            operator=ConditionOperator.GT,
            threshold=0.0,
        )
        
        assert cond.evaluate({"other_key": 100}) is False


class TestCorrelationRule:
    """Test CorrelationRule model."""
    
    def test_rule_creation(self):
        """Rule created with required fields."""
        rule = CorrelationRule(
            rule_id="TEST001",
            name="Test Rule",
            description="A test rule",
            conditions=[
                RuleCondition(
                    fact_key="test_key",
                    operator=ConditionOperator.GT,
                    threshold=50.0,
                ),
            ],
            action=RuleAction.CAP,
            action_value=60.0,
            severity=RuleSeverity.HIGH,
        )
        
        assert rule.rule_id == "TEST001"
        assert rule.action == RuleAction.CAP
        assert rule.severity == RuleSeverity.HIGH
    
    def test_rule_evaluation_and_logic(self):
        """Rule AND logic requires all conditions."""
        rule = CorrelationRule(
            rule_id="AND_RULE",
            name="AND Rule",
            description="Multiple conditions with AND",
            conditions=[
                RuleCondition(fact_key="a", operator=ConditionOperator.GT, threshold=5.0),
                RuleCondition(fact_key="b", operator=ConditionOperator.LT, threshold=10.0),
            ],
            logic="AND",
            action=RuleAction.CAP,
            action_value=50.0,
            severity=RuleSeverity.HIGH,
        )
        
        assert rule.evaluate({"a": 10, "b": 5}) is True  # Both met
        assert rule.evaluate({"a": 10, "b": 15}) is False  # Only first met
        assert rule.evaluate({"a": 3, "b": 5}) is False  # Only second met
    
    def test_rule_evaluation_or_logic(self):
        """Rule OR logic requires any condition."""
        rule = CorrelationRule(
            rule_id="OR_RULE",
            name="OR Rule",
            description="Multiple conditions with OR",
            conditions=[
                RuleCondition(fact_key="a", operator=ConditionOperator.GT, threshold=5.0),
                RuleCondition(fact_key="b", operator=ConditionOperator.LT, threshold=10.0),
            ],
            logic="OR",
            action=RuleAction.CAP,
            action_value=50.0,
            severity=RuleSeverity.HIGH,
        )
        
        assert rule.evaluate({"a": 10, "b": 5}) is True  # Both met
        assert rule.evaluate({"a": 10, "b": 15}) is True  # First met
        assert rule.evaluate({"a": 3, "b": 5}) is True  # Second met
        assert rule.evaluate({"a": 3, "b": 15}) is False  # Neither met
    
    def test_disabled_rule_doesnt_fire(self):
        """Disabled rules don't evaluate."""
        rule = CorrelationRule(
            rule_id="DISABLED",
            name="Disabled Rule",
            description="Should not fire",
            conditions=[
                RuleCondition(fact_key="a", operator=ConditionOperator.GT, threshold=0.0),
            ],
            action=RuleAction.CAP,
            action_value=50.0,
            severity=RuleSeverity.HIGH,
            enabled=False,
        )
        
        assert rule.evaluate({"a": 100}) is False


# ============================================================================
# STORY 5.1: ENGINE TESTS
# ============================================================================

class TestCorrelationEngine:
    """Test CorrelationEngine precedence logic."""
    
    @pytest.fixture
    def sample_rules(self):
        """Sample rules for testing precedence."""
        return [
            # Override (highest precedence)
            CorrelationRule(
                rule_id="OVR001",
                name="Critical Override",
                description="Override to 20",
                conditions=[
                    RuleCondition(
                        fact_key="critical_flag",
                        operator=ConditionOperator.TRUE,
                    ),
                ],
                action=RuleAction.OVERRIDE,
                action_value=20.0,
                severity=RuleSeverity.CRITICAL,
                precedence=100,
            ),
            # Cap
            CorrelationRule(
                rule_id="CAP001",
                name="High Leverage Cap",
                description="Cap at 50",
                conditions=[
                    RuleCondition(
                        fact_key="leverage",
                        operator=ConditionOperator.GT,
                        threshold=3.0,
                    ),
                ],
                action=RuleAction.CAP,
                action_value=50.0,
                severity=RuleSeverity.HIGH,
                precedence=50,
            ),
            # Floor
            CorrelationRule(
                rule_id="FLR001",
                name="Strong FCF Floor",
                description="Floor at 40",
                conditions=[
                    RuleCondition(
                        fact_key="fcf_positive",
                        operator=ConditionOperator.TRUE,
                    ),
                ],
                action=RuleAction.FLOOR,
                action_value=40.0,
                severity=RuleSeverity.MEDIUM,
                precedence=30,
            ),
            # Adjustment
            CorrelationRule(
                rule_id="ADJ001",
                name="Revenue Growth Bonus",
                description="+5 points",
                conditions=[
                    RuleCondition(
                        fact_key="revenue_growth",
                        operator=ConditionOperator.GT,
                        threshold=0.1,
                    ),
                ],
                action=RuleAction.ADJUST,
                action_value=5.0,
                severity=RuleSeverity.LOW,
                precedence=10,
            ),
        ]
    
    def test_no_matching_rules(self, sample_rules):
        """Score unchanged when no rules match."""
        engine = CorrelationEngine(sample_rules)
        
        result = engine.evaluate(
            facts={"unrelated_key": 100},
            base_score=75.0,
        )
        
        assert result.final_score == 75.0
        assert result.rules_fired == 0
        assert not result.has_overrides
    
    def test_override_wins_over_all(self, sample_rules):
        """Override takes precedence over everything."""
        engine = CorrelationEngine(sample_rules)
        
        result = engine.evaluate(
            facts={
                "critical_flag": True,
                "leverage": 5.0,  # Would trigger cap too
                "revenue_growth": 0.15,  # Would trigger adjustment
            },
            base_score=75.0,
        )
        
        assert result.final_score == 20.0  # Override wins
        assert result.rules_fired == 1
    
    def test_cap_applied(self, sample_rules):
        """Cap limits maximum score."""
        engine = CorrelationEngine(sample_rules)
        
        result = engine.evaluate(
            facts={"leverage": 5.0},
            base_score=75.0,
        )
        
        assert result.final_score == 50.0  # Capped
        assert result.rules_fired == 1
    
    def test_floor_applied(self, sample_rules):
        """Floor sets minimum score."""
        engine = CorrelationEngine(sample_rules)
        
        result = engine.evaluate(
            facts={"fcf_positive": True},
            base_score=30.0,  # Below floor
        )
        
        assert result.final_score == 40.0  # Floored
        assert result.rules_fired == 1
    
    def test_adjustment_applied(self, sample_rules):
        """Adjustment adds/subtracts points."""
        engine = CorrelationEngine(sample_rules)
        
        result = engine.evaluate(
            facts={"revenue_growth": 0.15},
            base_score=70.0,
        )
        
        assert result.final_score == 75.0  # +5 adjustment
        assert result.rules_fired == 1
    
    def test_adjustment_then_cap(self, sample_rules):
        """Adjustment applied before cap."""
        engine = CorrelationEngine(sample_rules)
        
        result = engine.evaluate(
            facts={
                "leverage": 5.0,  # Cap at 50
                "revenue_growth": 0.15,  # +5
            },
            base_score=70.0,
        )
        
        # 70 + 5 = 75, then capped to 50
        assert result.final_score == 50.0
        assert result.rules_fired >= 2
    
    def test_traces_generated(self, sample_rules):
        """Traces generated for each override."""
        engine = CorrelationEngine(sample_rules)
        
        result = engine.evaluate(
            facts={"leverage": 5.0},
            base_score=75.0,
        )
        
        assert len(result.traces) == 1
        trace = result.traces[0]
        assert trace.rule_id == "CAP001"
        assert trace.score_before == 75.0
        assert trace.score_after == 50.0


# ============================================================================
# STORY 5.2: RULEBOOK TESTS
# ============================================================================

class TestV1Rulebook:
    """Test V1 Rulebook."""
    
    def test_rulebook_has_minimum_rules(self):
        """V1 has at least 10 rules."""
        assert len(V1_RULEBOOK) >= 10
    
    def test_rulebook_has_all_severity_levels(self):
        """Rulebook covers all severity levels."""
        severities = {r.severity for r in V1_RULEBOOK}
        
        assert RuleSeverity.CRITICAL in severities
        assert RuleSeverity.HIGH in severities
        assert RuleSeverity.MEDIUM in severities
        assert RuleSeverity.LOW in severities
    
    def test_rulebook_has_all_action_types(self):
        """Rulebook covers all action types."""
        actions = {r.action for r in V1_RULEBOOK}
        
        assert RuleAction.OVERRIDE in actions
        assert RuleAction.CAP in actions
        assert RuleAction.FLOOR in actions
        assert RuleAction.ADJUST in actions
    
    def test_get_rulebook_v1(self):
        """get_rulebook returns V1."""
        rulebook = get_rulebook("v1")
        assert rulebook == V1_RULEBOOK
    
    def test_going_concern_rule_fires(self):
        """Going concern rule triggers override."""
        engine = CorrelationEngine(V1_RULEBOOK)
        
        result = engine.evaluate(
            facts={"going_concern_flag": True},
            base_score=80.0,
        )
        
        assert result.final_score == 20.0
        assert result.traces[0].rule_id == "CR001"
    
    def test_high_leverage_rule_fires(self):
        """High leverage rule triggers cap."""
        engine = CorrelationEngine(V1_RULEBOOK)
        
        result = engine.evaluate(
            facts={"debt_to_equity": 4.0},
            base_score=80.0,
        )
        
        assert result.final_score == 50.0
        assert "CAP001" in [t.rule_id for t in result.traces]
    
    def test_positive_adjustment(self):
        """High ROE triggers positive adjustment."""
        engine = CorrelationEngine(V1_RULEBOOK)
        
        result = engine.evaluate(
            facts={"return_on_equity": 0.20},
            base_score=70.0,
        )
        
        assert result.final_score == 75.0  # +5


# ============================================================================
# STORY 5.3: TRACEABILITY TESTS
# ============================================================================

class TestOverrideTrace:
    """Test OverrideTrace model."""
    
    def test_trace_creation(self):
        """Trace created with required fields."""
        trace = OverrideTrace(
            rule_id="TEST001",
            rule_name="Test Rule",
            severity=RuleSeverity.HIGH,
            action=RuleAction.CAP,
            triggering_facts=[{"fact_key": "leverage", "value": 4.0}],
            thresholds={"leverage": 3.0},
            score_before=75.0,
            score_after=50.0,
            impact="Capped score at 50",
        )
        
        assert trace.score_delta == -25.0


class TestOverrideTracer:
    """Test OverrideTracer class."""
    
    def test_trace_to_record(self):
        """Trace converts to OverrideRecord."""
        tracer = OverrideTracer()
        
        trace = OverrideTrace(
            rule_id="CAP001",
            rule_name="High Leverage Cap",
            severity=RuleSeverity.HIGH,
            action=RuleAction.CAP,
            triggering_facts=[{"fact_key": "leverage", "value": 4.0}],
            thresholds={"leverage": 3.0},
            score_before=75.0,
            score_after=50.0,
            impact="Capped score at 50",
            evidence_refs=["ref1", "ref2"],
        )
        
        record = tracer.trace_to_record(trace)
        
        assert record.rule_id == "CAP001"
        assert record.trigger_facts == ["leverage"]
        assert record.impact == "Capped score at 50"
        assert record.evidence_refs == ["ref1", "ref2"]
    
    def test_result_to_records(self):
        """Result traces convert to records."""
        tracer = OverrideTracer()
        engine = CorrelationEngine(V1_RULEBOOK)
        
        result = engine.evaluate(
            facts={"debt_to_equity": 4.0},
            base_score=80.0,
        )
        
        records = tracer.result_to_records(result)
        
        assert len(records) >= 1
        assert all(hasattr(r, "rule_id") for r in records)


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestCorrelationIntegration:
    """Integration tests for full correlation flow."""
    
    def test_full_flow_with_multiple_rules(self):
        """Full flow with multiple rule types."""
        engine = CorrelationEngine(V1_RULEBOOK)
        tracer = OverrideTracer()
        
        result = engine.evaluate(
            facts={
                "debt_to_equity": 4.0,  # Cap at 50
                "current_ratio": 2.5,   # +5 adjustment
            },
            base_score=80.0,
        )
        
        # 80 + 5 = 85, then capped to 50
        assert result.final_score == 50.0
        assert result.has_overrides
        
        records = tracer.result_to_records(result)
        assert len(records) >= 1
    
    def test_imports_from_blackboard(self):
        """All correlation exports accessible from blackboard."""
        from src.blackboard import (
            RuleSeverity,
            RuleAction,
            ConditionOperator,
            CorrelationRule,
            CorrelationEngine,
            OverrideTracer,
            V1_RULEBOOK,
        )
        
        assert RuleSeverity.CRITICAL
        assert RuleAction.OVERRIDE
        assert ConditionOperator.GT
        assert CorrelationRule
        assert CorrelationEngine
        assert OverrideTracer
        assert len(V1_RULEBOOK) >= 10
