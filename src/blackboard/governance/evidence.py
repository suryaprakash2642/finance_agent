"""
Evidence Validator (governance.v1)

EPIC 3: Hypothesis Governance + Lifecycle
Story 3.3: Evidence Standard for Critical Claims

This module validates evidence standards for hypothesis claims:
- Minimum evidence requirements
- Critical claim detection via keywords
- A1 Evidence Trigger routing for critical claims without evidence

LOCKED RULES:
- Minimum evidence items per hypothesis
- Critical-without-evidence → A1 Evidence Trigger path
"""

import re
from typing import List, Tuple

from ..models import HypothesisEntry
from .models import (
    EvidenceStandard,
    EvidenceValidationResult,
    HypothesisRouting,
)


# ============================================================================
# CRITICAL CLAIM DETECTION
# ============================================================================

def is_critical_claim(
    claim: str,
    keywords: List[str] = None,
) -> Tuple[bool, List[str]]:
    """
    Detect if a claim is critical based on keywords.
    
    Case-insensitive keyword matching with word boundaries.
    
    Args:
        claim: The hypothesis claim text
        keywords: Keywords to match (uses defaults if None)
        
    Returns:
        Tuple of (is_critical, matched_keywords)
        
    Example:
        >>> is_critical, matches = is_critical_claim("This is a RED FLAG for fraud")
        >>> is_critical
        True
        >>> matches
        ['red flag', 'fraud']
    """
    if keywords is None:
        keywords = [
            "critical",
            "red flag",
            "material weakness",
            "going concern",
            "fraud",
            "misstatement",
            "high risk",
            "severe",
            "significant deficiency",
        ]
    
    claim_lower = claim.lower()
    matched = []
    
    for keyword in keywords:
        # Match as whole phrase (word boundaries)
        pattern = r'\b' + re.escape(keyword.lower()) + r'\b'
        if re.search(pattern, claim_lower):
            matched.append(keyword)
    
    return len(matched) > 0, matched


# ============================================================================
# EVIDENCE VALIDATOR
# ============================================================================

class EvidenceValidator:
    """
    Validate evidence standards for hypothesis claims.
    
    Story 3.3: Evidence Standard for Critical Claims
    
    Key behaviors:
    1. Check minimum evidence refs for all claims
    2. Detect critical claims via keyword matching
    3. Apply stricter evidence requirement for critical claims
    4. Route critical-without-evidence to A1 trigger
    
    Example:
        >>> validator = EvidenceValidator()
        >>> result = validator.validate(hypothesis)
        >>> if result.routing == HypothesisRouting.A1_TRIGGER:
        ...     print("Route to A1 Evidence Trigger")
    """
    
    def __init__(
        self,
        standard: EvidenceStandard = None,
    ):
        """
        Initialize evidence validator.
        
        Args:
            standard: Evidence standard configuration
        """
        self._standard = standard or EvidenceStandard()
    
    @property
    def config(self) -> EvidenceStandard:
        """Get evidence standard configuration."""
        return self._standard
    
    def validate(
        self,
        hypothesis: HypothesisEntry,
    ) -> EvidenceValidationResult:
        """
        Validate evidence meets standard for this hypothesis.
        
        Args:
            hypothesis: The hypothesis to validate
            
        Returns:
            EvidenceValidationResult with routing decision
        """
        payload = hypothesis.payload
        claim = payload.claim
        evidence_refs = payload.evidence_refs
        evidence_count = len(evidence_refs)
        
        violations = []
        
        # Step 1: Detect if critical claim
        is_critical, matched_keywords = is_critical_claim(
            claim, 
            self._standard.critical_claim_keywords
        )
        
        # Step 2: Determine required evidence
        if is_critical:
            required = self._standard.min_evidence_for_critical
            if evidence_count < required:
                violations.append(
                    f"Critical claim requires {required} evidence refs, "
                    f"found {evidence_count}"
                )
        else:
            required = self._standard.min_evidence_refs
            if evidence_count < required:
                violations.append(
                    f"Claim requires {required} evidence refs, "
                    f"found {evidence_count}"
                )
        
        # Step 3: Check linked facts
        linked_facts_count = len(payload.linked_facts)
        if linked_facts_count < self._standard.min_linked_facts:
            violations.append(
                f"Requires {self._standard.min_linked_facts} linked facts, "
                f"found {linked_facts_count}"
            )
        
        # Step 4: Determine routing
        meets_standard = len(violations) == 0
        
        if meets_standard:
            routing = HypothesisRouting.ACCEPT
        elif is_critical:
            # Critical without sufficient evidence → A1 trigger
            routing = self._standard.route_critical_without_evidence
        else:
            # Non-critical without evidence → evidence needed
            routing = HypothesisRouting.EVIDENCE_NEEDED
        
        return EvidenceValidationResult(
            hypothesis_id=payload.hypothesis_id,
            is_critical_claim=is_critical,
            matched_keywords=matched_keywords,
            evidence_count=evidence_count,
            required_evidence=required,
            meets_standard=meets_standard,
            routing=routing,
            violations=violations,
        )
    
    def filter_valid(
        self,
        hypotheses: List[HypothesisEntry],
    ) -> Tuple[List[HypothesisEntry], List[EvidenceValidationResult]]:
        """
        Filter hypotheses by evidence standard.
        
        Args:
            hypotheses: List to filter
            
        Returns:
            Tuple of (valid, validation_results_for_invalid)
        """
        valid = []
        invalid_results = []
        
        for h in hypotheses:
            result = self.validate(h)
            if result.meets_standard:
                valid.append(h)
            else:
                invalid_results.append(result)
        
        return valid, invalid_results
    
    def get_a1_triggers(
        self,
        hypotheses: List[HypothesisEntry],
    ) -> List[EvidenceValidationResult]:
        """
        Get hypotheses that should route to A1 Evidence Trigger.
        
        Args:
            hypotheses: List to check
            
        Returns:
            List of results for A1-triggering hypotheses
        """
        triggers = []
        
        for h in hypotheses:
            result = self.validate(h)
            if result.routing == HypothesisRouting.A1_TRIGGER:
                triggers.append(result)
        
        return triggers
