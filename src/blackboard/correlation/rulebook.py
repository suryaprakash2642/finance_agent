"""
V1 Correlation Rulebook (correlation.v1)

EPIC 5: Forensic Overrides
Story 5.2: Correlation Rulebook v1 (10–15 rules)

This module contains the v1 minimum viable rulebook with deterministic
severity classification and caps/floors.

RULE CATEGORIES:
- Critical Overrides (precedence 90-100): Going concern, fraud flags
- High Severity Caps (precedence 50-89): Leverage, liquidity issues
- Medium Caps/Floors (precedence 30-49): Profitability, coverage
- Low Adjustments (precedence 1-29): Minor positive/negative signals
"""

from .models import (
    CorrelationRule,
    RuleCondition,
    RuleAction,
    RuleSeverity,
    ConditionOperator,
)


# ============================================================================
# CRITICAL OVERRIDES (Precedence 90-100)
# ============================================================================

RULE_CR001_GOING_CONCERN = CorrelationRule(
    rule_id="CR001",
    name="Going Concern Override",
    description="Force low score when going concern flag is present",
    conditions=[
        RuleCondition(
            fact_key="going_concern_flag",
            operator=ConditionOperator.TRUE,
        ),
    ],
    action=RuleAction.OVERRIDE,
    action_value=20.0,
    severity=RuleSeverity.CRITICAL,
    precedence=100,
)

RULE_CR002_FRAUD_INDICATOR = CorrelationRule(
    rule_id="CR002",
    name="Fraud Indicator Override",
    description="Force low score when fraud indicators present",
    conditions=[
        RuleCondition(
            fact_key="fraud_risk_score",
            operator=ConditionOperator.GT,
            threshold=0.8,
        ),
    ],
    action=RuleAction.OVERRIDE,
    action_value=15.0,
    severity=RuleSeverity.CRITICAL,
    precedence=99,
)


# ============================================================================
# HIGH SEVERITY CAPS (Precedence 50-89)
# ============================================================================

RULE_CAP001_HIGH_LEVERAGE = CorrelationRule(
    rule_id="CAP001",
    name="High Leverage Cap",
    description="Cap score when debt-to-equity ratio exceeds 3.0",
    conditions=[
        RuleCondition(
            fact_key="debt_to_equity",
            operator=ConditionOperator.GT,
            threshold=3.0,
        ),
    ],
    action=RuleAction.CAP,
    action_value=50.0,
    severity=RuleSeverity.HIGH,
    precedence=80,
)

RULE_CAP002_NEGATIVE_WORKING_CAPITAL = CorrelationRule(
    rule_id="CAP002",
    name="Negative Working Capital Cap",
    description="Cap score when working capital is negative",
    conditions=[
        RuleCondition(
            fact_key="working_capital",
            operator=ConditionOperator.LT,
            threshold=0.0,
        ),
    ],
    action=RuleAction.CAP,
    action_value=55.0,
    severity=RuleSeverity.HIGH,
    precedence=75,
)

RULE_CAP003_POOR_INTEREST_COVERAGE = CorrelationRule(
    rule_id="CAP003",
    name="Poor Interest Coverage Cap",
    description="Cap score when interest coverage ratio below 1.5",
    conditions=[
        RuleCondition(
            fact_key="interest_coverage_ratio",
            operator=ConditionOperator.LT,
            threshold=1.5,
        ),
    ],
    action=RuleAction.CAP,
    action_value=55.0,
    severity=RuleSeverity.HIGH,
    precedence=70,
)

RULE_CAP004_DISTRESS_ZONE_ALTMAN = CorrelationRule(
    rule_id="CAP004",
    name="Altman Z-Score Distress Cap",
    description="Cap score when Altman Z-score indicates distress zone (<1.8)",
    conditions=[
        RuleCondition(
            fact_key="altman_z_score",
            operator=ConditionOperator.LT,
            threshold=1.8,
        ),
    ],
    action=RuleAction.CAP,
    action_value=45.0,
    severity=RuleSeverity.HIGH,
    precedence=65,
)

RULE_CAP005_AUDIT_QUALIFICATION = CorrelationRule(
    rule_id="CAP005",
    name="Audit Qualification Cap",
    description="Cap score when auditor has issued qualified opinion",
    conditions=[
        RuleCondition(
            fact_key="audit_qualified",
            operator=ConditionOperator.TRUE,
        ),
    ],
    action=RuleAction.CAP,
    action_value=50.0,
    severity=RuleSeverity.HIGH,
    precedence=60,
)


# ============================================================================
# MEDIUM SEVERITY FLOORS (Precedence 30-49)
# ============================================================================

RULE_FLR001_LOW_QUICK_RATIO = CorrelationRule(
    rule_id="FLR001",
    name="Low Quick Ratio Floor",
    description="Floor score when quick ratio below 0.5 (severe liquidity risk)",
    conditions=[
        RuleCondition(
            fact_key="quick_ratio",
            operator=ConditionOperator.LT,
            threshold=0.5,
        ),
    ],
    action=RuleAction.FLOOR,
    action_value=30.0,
    severity=RuleSeverity.MEDIUM,
    precedence=45,
)

RULE_FLR002_POSITIVE_FCF_STREAK = CorrelationRule(
    rule_id="FLR002",
    name="Positive FCF Streak Floor",
    description="Floor score when company has consistent positive free cash flow",
    conditions=[
        RuleCondition(
            fact_key="fcf_streak_positive",
            operator=ConditionOperator.GTE,
            threshold=3.0,  # 3+ consecutive periods
        ),
    ],
    action=RuleAction.FLOOR,
    action_value=40.0,
    severity=RuleSeverity.MEDIUM,
    precedence=40,
)


# ============================================================================
# LOW SEVERITY ADJUSTMENTS (Precedence 1-29)
# ============================================================================

RULE_ADJ001_GROSS_MARGIN_DECLINE = CorrelationRule(
    rule_id="ADJ001",
    name="Gross Margin Decline Adjustment",
    description="Negative adjustment when gross margin declined >10% YoY",
    conditions=[
        RuleCondition(
            fact_key="gross_margin_change_pct",
            operator=ConditionOperator.LT,
            threshold=-10.0,
        ),
    ],
    action=RuleAction.ADJUST,
    action_value=-10.0,
    severity=RuleSeverity.MEDIUM,
    precedence=25,
)

RULE_ADJ002_REVENUE_DECLINE = CorrelationRule(
    rule_id="ADJ002",
    name="Revenue Decline Adjustment",
    description="Negative adjustment when revenue declined YoY",
    conditions=[
        RuleCondition(
            fact_key="revenue_yoy_change_pct",
            operator=ConditionOperator.LT,
            threshold=0.0,
        ),
    ],
    action=RuleAction.ADJUST,
    action_value=-5.0,
    severity=RuleSeverity.LOW,
    precedence=20,
)

RULE_ADJ003_STRONG_CURRENT_RATIO = CorrelationRule(
    rule_id="ADJ003",
    name="Strong Current Ratio Adjustment",
    description="Positive adjustment for strong current ratio (>2.0)",
    conditions=[
        RuleCondition(
            fact_key="current_ratio",
            operator=ConditionOperator.GT,
            threshold=2.0,
        ),
    ],
    action=RuleAction.ADJUST,
    action_value=5.0,
    severity=RuleSeverity.LOW,
    precedence=15,
)

RULE_ADJ004_HIGH_ROE = CorrelationRule(
    rule_id="ADJ004",
    name="High ROE Adjustment",
    description="Positive adjustment for high return on equity (>15%)",
    conditions=[
        RuleCondition(
            fact_key="return_on_equity",
            operator=ConditionOperator.GT,
            threshold=0.15,
        ),
    ],
    action=RuleAction.ADJUST,
    action_value=5.0,
    severity=RuleSeverity.LOW,
    precedence=10,
)


# ============================================================================
# V1 RULEBOOK ASSEMBLY
# ============================================================================

V1_RULEBOOK = [
    # Critical Overrides
    RULE_CR001_GOING_CONCERN,
    RULE_CR002_FRAUD_INDICATOR,
    # High Severity Caps
    RULE_CAP001_HIGH_LEVERAGE,
    RULE_CAP002_NEGATIVE_WORKING_CAPITAL,
    RULE_CAP003_POOR_INTEREST_COVERAGE,
    RULE_CAP004_DISTRESS_ZONE_ALTMAN,
    RULE_CAP005_AUDIT_QUALIFICATION,
    # Medium Severity Floors
    RULE_FLR001_LOW_QUICK_RATIO,
    RULE_FLR002_POSITIVE_FCF_STREAK,
    # Low Severity Adjustments
    RULE_ADJ001_GROSS_MARGIN_DECLINE,
    RULE_ADJ002_REVENUE_DECLINE,
    RULE_ADJ003_STRONG_CURRENT_RATIO,
    RULE_ADJ004_HIGH_ROE,
]


def get_rulebook(version: str = "v1") -> list:
    """
    Get rulebook by version.
    
    Args:
        version: Rulebook version ("v1")
        
    Returns:
        List of CorrelationRule objects
    """
    if version == "v1":
        return V1_RULEBOOK
    raise ValueError(f"Unknown rulebook version: {version}")


def get_rule_by_id(rule_id: str) -> CorrelationRule:
    """
    Get specific rule by ID.
    
    Args:
        rule_id: Rule identifier
        
    Returns:
        CorrelationRule
        
    Raises:
        ValueError if rule not found
    """
    for rule in V1_RULEBOOK:
        if rule.rule_id == rule_id:
            return rule
    raise ValueError(f"Rule not found: {rule_id}")


def list_rules_by_severity(severity: RuleSeverity) -> list:
    """Get all rules of a specific severity."""
    return [r for r in V1_RULEBOOK if r.severity == severity]


def list_rules_by_action(action: RuleAction) -> list:
    """Get all rules of a specific action type."""
    return [r for r in V1_RULEBOOK if r.action == action]
