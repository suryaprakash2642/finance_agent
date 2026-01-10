"""
Hypothesis Budget Enforcer (governance.v1)

EPIC 3: Hypothesis Governance + Lifecycle
Story 3.1: Hypothesis Budgets + Min Confidence Gate

This module enforces hypothesis budgets and confidence gates:
- Max hypotheses per agent per run
- Min confidence threshold for acceptance
- Low-confidence routing to evidence queue

LOCKED RULES:
- Each analyst writes up to N hypotheses
- Low-confidence → "evidence needed" queue
- Budget overflow → rejection
"""

from collections import defaultdict
from typing import Dict, List

from ..models import HypothesisEntry
from .models import (
    HypothesisBudget,
    BudgetCheckResult,
    ConfidenceGateResult,
    HypothesisRouting,
)


# ============================================================================
# BUDGET ENFORCER
# ============================================================================

class HypothesisBudgetEnforcer:
    """
    Enforce hypothesis budgets per analyst agent.
    
    Story 3.1: Hypothesis Budgets + Min Confidence Gate
    
    Controls:
    1. Budget check: Agent cannot exceed max hypotheses
    2. Confidence gate: Low confidence routes to evidence queue
    
    Example:
        >>> enforcer = HypothesisBudgetEnforcer()
        >>> budget_result = enforcer.check_budget("analyst_1", existing)
        >>> if not budget_result.is_within_budget:
        ...     print("Budget exceeded!")
        
        >>> gate_result = enforcer.check_confidence(hypothesis)
        >>> if gate_result.routing == HypothesisRouting.EVIDENCE_NEEDED:
        ...     print("Route to evidence queue")
    """
    
    def __init__(
        self,
        budget: HypothesisBudget = None,
    ):
        """
        Initialize budget enforcer.
        
        Args:
            budget: Budget configuration (uses defaults if None)
        """
        self._budget = budget or HypothesisBudget()
    
    @property
    def config(self) -> HypothesisBudget:
        """Get budget configuration."""
        return self._budget
    
    def check_budget(
        self,
        agent_id: str,
        existing_hypotheses: List[HypothesisEntry],
    ) -> BudgetCheckResult:
        """
        Check if an agent is within budget to write more hypotheses.
        
        Args:
            agent_id: The analyst agent ID
            existing_hypotheses: All existing hypotheses in the run
            
        Returns:
            BudgetCheckResult with budget status and routing
        """
        # Count hypotheses by this agent
        agent_count = sum(
            1 for h in existing_hypotheses
            if h.payload.agent_id == agent_id
        )
        
        max_allowed = self._budget.max_hypotheses_per_agent
        remaining = max_allowed - agent_count
        is_within = remaining > 0
        
        routing = (
            HypothesisRouting.ACCEPT 
            if is_within 
            else self._budget.budget_overflow_routing
        )
        
        return BudgetCheckResult(
            agent_id=agent_id,
            current_count=agent_count,
            max_allowed=max_allowed,
            budget_remaining=remaining,
            is_within_budget=is_within,
            routing=routing,
        )
    
    def check_confidence(
        self,
        hypothesis: HypothesisEntry,
    ) -> ConfidenceGateResult:
        """
        Apply confidence gate to determine routing.
        
        Low-confidence hypotheses are routed to "evidence needed"
        queue instead of being rejected outright.
        
        Args:
            hypothesis: The hypothesis to check
            
        Returns:
            ConfidenceGateResult with routing decision
        """
        confidence = hypothesis.payload.confidence
        threshold = self._budget.min_confidence_threshold
        passes = confidence >= threshold
        
        routing = (
            HypothesisRouting.ACCEPT
            if passes
            else self._budget.low_confidence_routing
        )
        
        return ConfidenceGateResult(
            hypothesis_id=hypothesis.payload.hypothesis_id,
            confidence=confidence,
            threshold=threshold,
            passes_gate=passes,
            routing=routing,
        )
    
    def check_all(
        self,
        agent_id: str,
        hypothesis: HypothesisEntry,
        existing_hypotheses: List[HypothesisEntry],
    ) -> tuple[BudgetCheckResult, ConfidenceGateResult]:
        """
        Run both budget and confidence checks.
        
        Args:
            agent_id: The analyst agent ID
            hypothesis: The new hypothesis to validate
            existing_hypotheses: All existing hypotheses in the run
            
        Returns:
            Tuple of (budget_result, confidence_result)
        """
        budget_result = self.check_budget(agent_id, existing_hypotheses)
        confidence_result = self.check_confidence(hypothesis)
        
        return budget_result, confidence_result
    
    def get_budget_summary(
        self,
        existing_hypotheses: List[HypothesisEntry],
    ) -> Dict[str, BudgetCheckResult]:
        """
        Get budget summary for all agents.
        
        Args:
            existing_hypotheses: All hypotheses in the run
            
        Returns:
            Dict mapping agent_id to their budget status
        """
        # Group by agent
        agent_hypotheses: Dict[str, List[HypothesisEntry]] = defaultdict(list)
        for h in existing_hypotheses:
            agent_hypotheses[h.payload.agent_id].append(h)
        
        # Check each agent
        results = {}
        for agent_id in agent_hypotheses:
            results[agent_id] = self.check_budget(agent_id, existing_hypotheses)
        
        return results
    
    def filter_by_confidence(
        self,
        hypotheses: List[HypothesisEntry],
    ) -> tuple[List[HypothesisEntry], List[HypothesisEntry]]:
        """
        Split hypotheses by confidence threshold.
        
        Args:
            hypotheses: List of hypotheses to filter
            
        Returns:
            Tuple of (accepted, needs_evidence)
        """
        accepted = []
        needs_evidence = []
        
        for h in hypotheses:
            result = self.check_confidence(h)
            if result.passes_gate:
                accepted.append(h)
            else:
                needs_evidence.append(h)
        
        return accepted, needs_evidence
