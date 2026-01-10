"""
Reference Validator (governance.v1)

EPIC 3: Hypothesis Governance + Lifecycle
Story 3.4: Evidence Reference Validator

This module validates hypothesis references:
- Linked facts must exist in event store
- Evidence refs must be non-empty for critical claims
- Orphan hypotheses blocked from debate/judge

LOCKED RULES:
- Hypotheses must reference valid Fact IDs
- Prevent orphan hypotheses entering debate/judge
"""

from typing import List, Optional, Set, Tuple

from ..models import HypothesisEntry, FactEntry
from ..constants import LaneType
from ..event_store import EventStore
from .models import (
    ReferenceValidationResult,
    HypothesisRouting,
)


# ============================================================================
# REFERENCE VALIDATOR
# ============================================================================

class ReferenceValidator:
    """
    Validate hypothesis references before debate/judge.
    
    Story 3.4: Evidence Reference Validator
    
    Key behaviors:
    1. Verify all linked_facts exist in event store
    2. Check evidence_refs are not empty
    3. Block orphan hypotheses from debate/judge
    
    Example:
        >>> validator = ReferenceValidator(event_store)
        >>> result = validator.validate(hypothesis, run_id)
        >>> if result.is_orphan:
        ...     print("Blocked: orphan hypothesis")
    """
    
    def __init__(
        self,
        event_store: EventStore,
    ):
        """
        Initialize reference validator.
        
        Args:
            event_store: Event store for fact lookups
        """
        self._store = event_store
    
    def validate(
        self,
        hypothesis: HypothesisEntry,
        run_id: str,
    ) -> ReferenceValidationResult:
        """
        Validate all references for a hypothesis.
        
        Args:
            hypothesis: The hypothesis to validate
            run_id: Run ID for fact lookups
            
        Returns:
            ReferenceValidationResult with validation status
        """
        payload = hypothesis.payload
        blocking_reasons = []
        
        # Step 1: Get all valid fact IDs in this run
        valid_fact_ids = self._get_valid_fact_ids(run_id)
        
        # Step 2: Check linked facts exist
        missing_facts = []
        for fact_id in payload.linked_facts:
            if fact_id not in valid_fact_ids:
                missing_facts.append(fact_id)
        
        linked_facts_valid = len(missing_facts) == 0
        if not linked_facts_valid:
            blocking_reasons.append(
                f"Missing fact references: {missing_facts}"
            )
        
        # Step 3: Check evidence refs not empty
        evidence_refs_valid = len(payload.evidence_refs) > 0
        if not evidence_refs_valid:
            blocking_reasons.append("No evidence references provided")
        
        # Step 4: Determine orphan status and permissions
        is_orphan = not linked_facts_valid
        can_enter_debate = linked_facts_valid  # Must have valid refs
        can_enter_judge = linked_facts_valid and evidence_refs_valid
        
        return ReferenceValidationResult(
            hypothesis_id=payload.hypothesis_id,
            linked_facts_valid=linked_facts_valid,
            missing_fact_ids=missing_facts,
            evidence_refs_valid=evidence_refs_valid,
            is_orphan=is_orphan,
            can_enter_debate=can_enter_debate,
            can_enter_judge=can_enter_judge,
            blocking_reasons=blocking_reasons,
        )
    
    def _get_valid_fact_ids(self, run_id: str) -> Set[str]:
        """Get all valid fact IDs for a run."""
        facts = self._store.query_lane(run_id, LaneType.FACTS)
        return {
            f.payload.fact_id 
            for f in facts 
            if isinstance(f, FactEntry)
        }
    
    def filter_valid_for_debate(
        self,
        hypotheses: List[HypothesisEntry],
        run_id: str,
    ) -> Tuple[List[HypothesisEntry], List[str]]:
        """
        Filter hypotheses valid for debate.
        
        Args:
            hypotheses: List to filter
            run_id: Run ID for fact lookups
            
        Returns:
            Tuple of (valid_for_debate, blocked_ids)
        """
        valid = []
        blocked_ids = []
        
        for h in hypotheses:
            result = self.validate(h, run_id)
            if result.can_enter_debate:
                valid.append(h)
            else:
                blocked_ids.append(h.payload.hypothesis_id)
        
        return valid, blocked_ids
    
    def filter_valid_for_judge(
        self,
        hypotheses: List[HypothesisEntry],
        run_id: str,
    ) -> Tuple[List[HypothesisEntry], List[str]]:
        """
        Filter hypotheses valid for judge inputs.
        
        More strict than debate: requires evidence refs.
        
        Args:
            hypotheses: List to filter
            run_id: Run ID for fact lookups
            
        Returns:
            Tuple of (valid_for_judge, blocked_ids)
        """
        valid = []
        blocked_ids = []
        
        for h in hypotheses:
            result = self.validate(h, run_id)
            if result.can_enter_judge:
                valid.append(h)
            else:
                blocked_ids.append(h.payload.hypothesis_id)
        
        return valid, blocked_ids
    
    def get_orphans(
        self,
        hypotheses: List[HypothesisEntry],
        run_id: str,
    ) -> List[ReferenceValidationResult]:
        """
        Get all orphan hypotheses.
        
        Args:
            hypotheses: List to check
            run_id: Run ID for fact lookups
            
        Returns:
            List of validation results for orphans
        """
        orphans = []
        
        for h in hypotheses:
            result = self.validate(h, run_id)
            if result.is_orphan:
                orphans.append(result)
        
        return orphans
