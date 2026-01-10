"""
Correlation Engine (correlation.v1)

EPIC 5: Forensic Overrides
Story 5.1: Correlation Rule DSL + Precedence

This module implements the correlation rule engine with deterministic precedence.

PRECEDENCE ORDER (A2 Locked):
1. OVERRIDE actions (highest) - Force specific score
2. CAP actions - Apply maximum limit
3. FLOOR actions - Apply minimum limit
4. ADJUST actions (lowest) - Add/subtract points

Within each action type, rules are sorted by precedence value (higher = first).
"""

from typing import Any, Dict, List, Tuple

from .models import (
    CorrelationRule,
    CorrelationResult,
    OverrideTrace,
    RuleAction,
    RuleSeverity,
)


# Action type precedence (lower number = higher precedence)
ACTION_PRECEDENCE = {
    RuleAction.OVERRIDE: 1,
    RuleAction.CAP: 2,
    RuleAction.FLOOR: 3,
    RuleAction.ADJUST: 4,
}


class CorrelationEngine:
    """
    Evaluate correlation rules with deterministic precedence.
    
    Story 5.1: Correlation Rule DSL + Precedence
    
    Key behaviors:
    1. Rules sorted by action type precedence, then by rule precedence
    2. OVERRIDE: First matching override wins (sets exact score)
    3. CAP: All caps evaluated, lowest cap applied
    4. FLOOR: All floors evaluated, highest floor applied
    5. ADJUST: All adjustments summed
    
    Example:
        >>> engine = CorrelationEngine(rulebook)
        >>> result = engine.evaluate(facts, base_score=75.0)
        >>> print(f"Final: {result.final_score}")
    """
    
    def __init__(self, rulebook: List[CorrelationRule]):
        """
        Initialize engine with rulebook.
        
        Args:
            rulebook: List of correlation rules
        """
        self._rules = sorted(
            [r for r in rulebook if r.enabled],
            key=lambda r: (ACTION_PRECEDENCE[r.action], -r.precedence)
        )
    
    @property
    def rules(self) -> List[CorrelationRule]:
        """Get rules in precedence order."""
        return self._rules
    
    def evaluate(
        self,
        facts: Dict[str, Any],
        base_score: float,
        evidence_refs: List[str] = None,
    ) -> CorrelationResult:
        """
        Evaluate all rules against facts and compute final score.
        
        Args:
            facts: Dictionary of fact_key -> value
            base_score: Score before overrides
            evidence_refs: Optional evidence references to attach
            
        Returns:
            CorrelationResult with final score and traces
        """
        evidence_refs = evidence_refs or []
        current_score = base_score
        traces: List[OverrideTrace] = []
        rules_fired = 0
        
        # Collect matching rules by action type
        matching_overrides: List[Tuple[CorrelationRule, Dict]] = []
        matching_caps: List[Tuple[CorrelationRule, Dict]] = []
        matching_floors: List[Tuple[CorrelationRule, Dict]] = []
        matching_adjusts: List[Tuple[CorrelationRule, Dict]] = []
        
        for rule in self._rules:
            if rule.evaluate(facts):
                matching_facts = rule.get_matching_facts(facts)
                
                if rule.action == RuleAction.OVERRIDE:
                    matching_overrides.append((rule, matching_facts))
                elif rule.action == RuleAction.CAP:
                    matching_caps.append((rule, matching_facts))
                elif rule.action == RuleAction.FLOOR:
                    matching_floors.append((rule, matching_facts))
                elif rule.action == RuleAction.ADJUST:
                    matching_adjusts.append((rule, matching_facts))
        
        # Apply in precedence order
        
        # 1. OVERRIDE - First one wins
        if matching_overrides:
            rule, matched = matching_overrides[0]
            score_before = current_score
            current_score = rule.action_value
            traces.append(self._create_trace(
                rule, matched, score_before, current_score, evidence_refs
            ))
            rules_fired += 1
            # Override stops further processing
            return CorrelationResult(
                original_score=base_score,
                final_score=current_score,
                rules_evaluated=len(self._rules),
                rules_fired=rules_fired,
                traces=traces,
            )
        
        # 2. ADJUST - Sum all adjustments first
        total_adjustment = 0.0
        for rule, matched in matching_adjusts:
            total_adjustment += rule.action_value
            rules_fired += 1
        
        if total_adjustment != 0:
            score_before = current_score
            current_score += total_adjustment
            # Create combined trace for adjustments
            if matching_adjusts:
                for rule, matched in matching_adjusts:
                    traces.append(self._create_trace(
                        rule, matched, score_before, 
                        score_before + rule.action_value, 
                        evidence_refs
                    ))
        
        # 3. CAP - Apply lowest cap
        if matching_caps:
            lowest_cap = min(r.action_value for r, _ in matching_caps)
            if current_score > lowest_cap:
                # Find the rule that set this cap
                for rule, matched in matching_caps:
                    if rule.action_value == lowest_cap:
                        score_before = current_score
                        current_score = lowest_cap
                        traces.append(self._create_trace(
                            rule, matched, score_before, current_score, evidence_refs
                        ))
                        rules_fired += 1
                        break
        
        # 4. FLOOR - Apply highest floor
        if matching_floors:
            highest_floor = max(r.action_value for r, _ in matching_floors)
            if current_score < highest_floor:
                # Find the rule that set this floor
                for rule, matched in matching_floors:
                    if rule.action_value == highest_floor:
                        score_before = current_score
                        current_score = highest_floor
                        traces.append(self._create_trace(
                            rule, matched, score_before, current_score, evidence_refs
                        ))
                        rules_fired += 1
                        break
        
        # Clamp final score to valid range
        current_score = max(0.0, min(100.0, current_score))
        
        return CorrelationResult(
            original_score=base_score,
            final_score=current_score,
            rules_evaluated=len(self._rules),
            rules_fired=rules_fired,
            traces=traces,
        )
    
    def _create_trace(
        self,
        rule: CorrelationRule,
        matching_facts: Dict[str, Any],
        score_before: float,
        score_after: float,
        evidence_refs: List[str],
    ) -> OverrideTrace:
        """Create an override trace for a fired rule."""
        # Build triggering facts list
        triggering = [
            {"fact_key": k, "value": v}
            for k, v in matching_facts.items()
        ]
        
        # Build thresholds from conditions
        thresholds = {}
        for cond in rule.conditions:
            if cond.threshold is not None:
                thresholds[cond.fact_key] = cond.threshold
        
        # Build impact description
        if rule.action == RuleAction.OVERRIDE:
            impact = f"Override score to {rule.action_value}"
        elif rule.action == RuleAction.CAP:
            impact = f"Capped score at {rule.action_value}"
        elif rule.action == RuleAction.FLOOR:
            impact = f"Floored score at {rule.action_value}"
        elif rule.action == RuleAction.ADJUST:
            direction = "+" if rule.action_value > 0 else ""
            impact = f"Adjusted score by {direction}{rule.action_value}"
        else:
            impact = f"Applied {rule.action.value}"
        
        return OverrideTrace(
            rule_id=rule.rule_id,
            rule_name=rule.name,
            severity=rule.severity,
            action=rule.action,
            triggering_facts=triggering,
            thresholds=thresholds,
            score_before=score_before,
            score_after=score_after,
            impact=impact,
            evidence_refs=evidence_refs,
        )
    
    def get_applicable_rules(
        self,
        facts: Dict[str, Any],
    ) -> List[CorrelationRule]:
        """Get all rules that would fire for given facts."""
        return [r for r in self._rules if r.evaluate(facts)]
    
    def explain_evaluation(
        self,
        facts: Dict[str, Any],
    ) -> str:
        """Generate human-readable explanation of rule evaluation."""
        lines = ["Correlation Engine Evaluation:"]
        lines.append(f"  Total rules: {len(self._rules)}")
        
        applicable = self.get_applicable_rules(facts)
        lines.append(f"  Applicable rules: {len(applicable)}")
        
        if applicable:
            lines.append("  Matching rules:")
            for rule in applicable:
                lines.append(f"    - {rule.rule_id}: {rule.name} [{rule.action.value}]")
        
        return "\n".join(lines)
