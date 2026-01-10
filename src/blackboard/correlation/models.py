"""
Correlation Models (correlation.v1)

EPIC 5: Forensic Overrides (Correlation Engine + Rulebook)
Story 5.1: Correlation Rule DSL + Precedence
Story 5.3: Override Traceability Standard

This module defines all models for the correlation framework.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ============================================================================
# ENUMS
# ============================================================================

class RuleSeverity(str, Enum):
    """
    Severity classification for correlation rules.
    
    Story 5.2: Deterministic severity.
    """
    LOW = "low"           # Informational, minor adjustment
    MEDIUM = "medium"     # Score adjustment
    HIGH = "high"         # Cap/floor applied
    CRITICAL = "critical" # Hard override, mandatory


class RuleAction(str, Enum):
    """
    Action types for correlation rules.
    
    Story 5.1: Precedence order (highest to lowest):
    - OVERRIDE: Force specific score (highest precedence)
    - CAP: Maximum score limit
    - FLOOR: Minimum score limit
    - ADJUST: Add/subtract points (lowest precedence)
    """
    OVERRIDE = "override"  # Force specific score
    CAP = "cap"            # Maximum score limit
    FLOOR = "floor"        # Minimum score limit
    ADJUST = "adjust"      # Add/subtract points


class ConditionOperator(str, Enum):
    """
    Operators for rule conditions.
    """
    GT = "gt"           # Greater than
    GTE = "gte"         # Greater than or equal
    LT = "lt"           # Less than
    LTE = "lte"         # Less than or equal
    EQ = "eq"           # Equal to
    NEQ = "neq"         # Not equal to
    BETWEEN = "between" # Between two values (inclusive)
    EXISTS = "exists"   # Fact key exists
    TRUE = "true"       # Boolean true
    FALSE = "false"     # Boolean false


# ============================================================================
# RULE CONDITION MODEL
# ============================================================================

class RuleCondition(BaseModel):
    """
    Single condition in a correlation rule.
    
    Story 5.1: Rule DSL.
    
    Example:
        >>> cond = RuleCondition(
        ...     fact_key="debt_to_equity",
        ...     operator=ConditionOperator.GT,
        ...     threshold=3.0,
        ... )
    """
    
    fact_key: str = Field(
        ...,
        description="Key of the fact to evaluate (e.g., 'debt_to_equity')"
    )
    
    operator: ConditionOperator = Field(
        ...,
        description="Comparison operator"
    )
    
    threshold: Optional[float] = Field(
        None,
        description="Threshold value for comparison"
    )
    
    threshold_upper: Optional[float] = Field(
        None,
        description="Upper threshold for BETWEEN operator"
    )
    
    def evaluate(self, facts: Dict[str, Any]) -> bool:
        """
        Evaluate this condition against provided facts.
        
        Args:
            facts: Dictionary of fact_key -> value
            
        Returns:
            True if condition is met
        """
        # Check if fact exists
        if self.operator == ConditionOperator.EXISTS:
            return self.fact_key in facts
        
        # Get fact value
        if self.fact_key not in facts:
            return False
        
        value = facts[self.fact_key]
        
        # Boolean operators
        if self.operator == ConditionOperator.TRUE:
            return bool(value) is True
        if self.operator == ConditionOperator.FALSE:
            return bool(value) is False
        
        # Numeric comparisons
        if not isinstance(value, (int, float)):
            return False
        
        if self.threshold is None:
            return False
        
        if self.operator == ConditionOperator.GT:
            return value > self.threshold
        elif self.operator == ConditionOperator.GTE:
            return value >= self.threshold
        elif self.operator == ConditionOperator.LT:
            return value < self.threshold
        elif self.operator == ConditionOperator.LTE:
            return value <= self.threshold
        elif self.operator == ConditionOperator.EQ:
            return value == self.threshold
        elif self.operator == ConditionOperator.NEQ:
            return value != self.threshold
        elif self.operator == ConditionOperator.BETWEEN:
            if self.threshold_upper is None:
                return False
            return self.threshold <= value <= self.threshold_upper
        
        return False


# ============================================================================
# CORRELATION RULE MODEL
# ============================================================================

class CorrelationRule(BaseModel):
    """
    Correlation rule definition.
    
    Story 5.1: Correlation Rule DSL + Precedence.
    
    Precedence is determined by:
    1. Action type (OVERRIDE > CAP > FLOOR > ADJUST)
    2. Explicit precedence value (higher = evaluated first within same action type)
    
    Example:
        >>> rule = CorrelationRule(
        ...     rule_id="CAP001",
        ...     name="High Leverage Cap",
        ...     description="Cap score when D/E ratio exceeds 3.0",
        ...     conditions=[RuleCondition(fact_key="debt_to_equity", ...)],
        ...     action=RuleAction.CAP,
        ...     action_value=50.0,
        ...     severity=RuleSeverity.HIGH,
        ...     precedence=50,
        ... )
    """
    
    rule_id: str = Field(
        ...,
        description="Unique rule identifier (e.g., 'CAP001')"
    )
    
    name: str = Field(
        ...,
        description="Human-readable rule name"
    )
    
    description: str = Field(
        ...,
        description="Detailed description of what this rule checks"
    )
    
    conditions: List[RuleCondition] = Field(
        ...,
        min_length=1,
        description="Conditions that must be met for rule to fire"
    )
    
    logic: str = Field(
        default="AND",
        pattern="^(AND|OR)$",
        description="Logic for combining conditions: 'AND' or 'OR'"
    )
    
    action: RuleAction = Field(
        ...,
        description="Action to take when rule fires"
    )
    
    action_value: float = Field(
        ...,
        description="Value for the action (score limit, adjustment amount, etc.)"
    )
    
    severity: RuleSeverity = Field(
        ...,
        description="Severity classification"
    )
    
    precedence: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Precedence within action type (1-100, higher = earlier)"
    )
    
    enabled: bool = Field(
        default=True,
        description="Whether rule is active"
    )
    
    def evaluate(self, facts: Dict[str, Any]) -> bool:
        """
        Evaluate if this rule fires for given facts.
        
        Args:
            facts: Dictionary of fact_key -> value
            
        Returns:
            True if rule conditions are met
        """
        if not self.enabled:
            return False
        
        results = [cond.evaluate(facts) for cond in self.conditions]
        
        if self.logic == "AND":
            return all(results)
        else:  # OR
            return any(results)
    
    def get_matching_facts(
        self, 
        facts: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Get facts that matched this rule's conditions."""
        matching = {}
        for cond in self.conditions:
            if cond.fact_key in facts and cond.evaluate(facts):
                matching[cond.fact_key] = facts[cond.fact_key]
        return matching


# ============================================================================
# OVERRIDE TRACE MODEL
# ============================================================================

class OverrideTrace(BaseModel):
    """
    Complete trace of a rule override.
    
    Story 5.3: Override Traceability Standard.
    
    Every override outputs:
    - rule_id
    - triggering facts
    - thresholds
    - impact
    - evidence refs
    """
    
    rule_id: str = Field(
        ...,
        description="ID of the triggered rule"
    )
    
    rule_name: str = Field(
        ...,
        description="Name of the triggered rule"
    )
    
    severity: RuleSeverity = Field(
        ...,
        description="Rule severity"
    )
    
    action: RuleAction = Field(
        ...,
        description="Action that was applied"
    )
    
    triggering_facts: List[Dict[str, Any]] = Field(
        ...,
        description="Facts that triggered this rule with their values"
    )
    
    thresholds: Dict[str, float] = Field(
        default_factory=dict,
        description="Thresholds that were exceeded"
    )
    
    score_before: float = Field(
        ...,
        description="Score before this override"
    )
    
    score_after: float = Field(
        ...,
        description="Score after this override"
    )
    
    impact: str = Field(
        ...,
        description="Human-readable impact description"
    )
    
    evidence_refs: List[str] = Field(
        default_factory=list,
        description="Evidence references supporting this override"
    )
    
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When override was applied"
    )
    
    @property
    def score_delta(self) -> float:
        """Calculate score change from this override."""
        return self.score_after - self.score_before


# ============================================================================
# CORRELATION RESULT MODEL
# ============================================================================

class CorrelationResult(BaseModel):
    """
    Complete result of correlation engine evaluation.
    """
    
    original_score: float = Field(
        ...,
        description="Score before any overrides"
    )
    
    final_score: float = Field(
        ...,
        description="Score after all overrides applied"
    )
    
    rules_evaluated: int = Field(
        ...,
        description="Total rules evaluated"
    )
    
    rules_fired: int = Field(
        ...,
        description="Rules that matched and applied"
    )
    
    traces: List[OverrideTrace] = Field(
        default_factory=list,
        description="Trace for each override applied"
    )
    
    @property
    def total_impact(self) -> float:
        """Total score change from all overrides."""
        return self.final_score - self.original_score
    
    @property
    def has_overrides(self) -> bool:
        """Whether any overrides were applied."""
        return len(self.traces) > 0
