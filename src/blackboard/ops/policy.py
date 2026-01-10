"""
Policy Enforcer (ops.v1)

EPIC 7: Production Ops
Story 7.3: Policy Enforcement (No Silent Success)

This module guarantees no "silent success" when evidence insufficient.
Logs all blocked writes and policy trips.
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from ..constants import LaneType, RoleType
from ..models import BlackboardEntry


class PolicyType(str, Enum):
    """
    Types of policies that can be enforced.
    
    Story 7.3: Policy enforcement.
    """
    EVIDENCE_MINIMUM = "evidence_minimum"
    HYPOTHESIS_GROUNDING = "hypothesis_grounding"
    ATTACK_EVIDENCE = "attack_evidence"
    RESOLUTION_RATIONALE = "resolution_rationale"
    CONFIDENCE_THRESHOLD = "confidence_threshold"
    FACT_QUALITY = "fact_quality"


class PolicyViolation(BaseModel):
    """
    Record of a policy violation.
    
    Story 7.3: Logs all blocked writes & policy trips.
    """
    
    policy: PolicyType = Field(
        ...,
        description="Policy that was violated"
    )
    
    entry_id: str = Field(
        ...,
        description="ID of the violating entry"
    )
    
    lane: LaneType = Field(
        ...,
        description="Lane of the entry"
    )
    
    reason: str = Field(
        ...,
        description="Why the policy was violated"
    )
    
    blocked: bool = Field(
        ...,
        description="Whether the write was blocked"
    )
    
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When violation occurred"
    )
    
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional violation context"
    )
    
    def to_log_entry(self) -> str:
        """Format as log entry."""
        action = "BLOCKED" if self.blocked else "WARNED"
        return (
            f"[POLICY-{action}] {self.policy.value}: {self.reason} | "
            f"Entry: {self.entry_id} | Lane: {self.lane.value}"
        )


class PolicyEnforcer:
    """
    Enforce policies to prevent silent success.
    
    Story 7.3: Policy Enforcement (No Silent Success).
    
    Guarantees:
    - No hypothesis without minimum evidence
    - No attack without supporting facts
    - No resolution without rationale
    - All violations logged
    
    Example:
        >>> enforcer = PolicyEnforcer()
        >>> violation = enforcer.check_entry(entry)
        >>> if violation and violation.blocked:
        ...     raise PolicyError(violation.reason)
    """
    
    # Policy thresholds
    MIN_EVIDENCE_REFS = 1
    MIN_HYPOTHESIS_CONFIDENCE = 0.1
    MIN_FACT_QUALITY = 0.3
    
    def __init__(self, strict_mode: bool = True):
        """
        Initialize policy enforcer.
        
        Args:
            strict_mode: If True, block violations. If False, only warn.
        """
        self.strict_mode = strict_mode
        self._violations: List[PolicyViolation] = []
    
    def check_entry(
        self,
        entry: BlackboardEntry,
    ) -> Optional[PolicyViolation]:
        """
        Check if an entry violates any policies.
        
        Story 7.3: Guarantees no "silent success".
        
        Args:
            entry: Entry to check
            
        Returns:
            PolicyViolation if violated, None otherwise
        """
        lane = entry.envelope.lane
        payload = entry.payload
        entry_id = entry.envelope.entry_id
        
        # Route to lane-specific checks
        if lane == LaneType.HYPOTHESES:
            return self._check_hypothesis(entry_id, payload)
        elif lane == LaneType.ATTACKS:
            return self._check_attack(entry_id, payload)
        elif lane == LaneType.RESOLUTIONS:
            return self._check_resolution(entry_id, payload)
        elif lane == LaneType.FACTS:
            return self._check_fact(entry_id, payload)
        
        return None
    
    def _check_hypothesis(
        self,
        entry_id: str,
        payload: Any,
    ) -> Optional[PolicyViolation]:
        """Check hypothesis policies."""
        # Check evidence minimum
        evidence_refs = getattr(payload, 'evidence_refs', []) or []
        if len(evidence_refs) < self.MIN_EVIDENCE_REFS:
            violation = PolicyViolation(
                policy=PolicyType.EVIDENCE_MINIMUM,
                entry_id=entry_id,
                lane=LaneType.HYPOTHESES,
                reason=f"Hypothesis has {len(evidence_refs)} evidence refs, minimum is {self.MIN_EVIDENCE_REFS}",
                blocked=self.strict_mode,
                context={
                    "evidence_count": len(evidence_refs),
                    "minimum": self.MIN_EVIDENCE_REFS,
                },
            )
            self._violations.append(violation)
            return violation
        
        # Check confidence threshold
        confidence = getattr(payload, 'confidence', 0)
        if confidence < self.MIN_HYPOTHESIS_CONFIDENCE:
            violation = PolicyViolation(
                policy=PolicyType.CONFIDENCE_THRESHOLD,
                entry_id=entry_id,
                lane=LaneType.HYPOTHESES,
                reason=f"Hypothesis confidence {confidence:.2f} below minimum {self.MIN_HYPOTHESIS_CONFIDENCE}",
                blocked=self.strict_mode,
                context={
                    "confidence": confidence,
                    "minimum": self.MIN_HYPOTHESIS_CONFIDENCE,
                },
            )
            self._violations.append(violation)
            return violation
        
        return None
    
    def _check_attack(
        self,
        entry_id: str,
        payload: Any,
    ) -> Optional[PolicyViolation]:
        """Check attack policies."""
        # Check attack has evidence
        evidence_refs = getattr(payload, 'evidence_refs', []) or []
        if len(evidence_refs) < self.MIN_EVIDENCE_REFS:
            violation = PolicyViolation(
                policy=PolicyType.ATTACK_EVIDENCE,
                entry_id=entry_id,
                lane=LaneType.ATTACKS,
                reason=f"Attack has {len(evidence_refs)} evidence refs, minimum is {self.MIN_EVIDENCE_REFS}",
                blocked=self.strict_mode,
                context={
                    "evidence_count": len(evidence_refs),
                    "minimum": self.MIN_EVIDENCE_REFS,
                },
            )
            self._violations.append(violation)
            return violation
        
        return None
    
    def _check_resolution(
        self,
        entry_id: str,
        payload: Any,
    ) -> Optional[PolicyViolation]:
        """Check resolution policies."""
        # Check rationale present
        rationale = getattr(payload, 'rationale', '')
        if not rationale or len(rationale.strip()) < 10:
            violation = PolicyViolation(
                policy=PolicyType.RESOLUTION_RATIONALE,
                entry_id=entry_id,
                lane=LaneType.RESOLUTIONS,
                reason="Resolution missing or has insufficient rationale",
                blocked=self.strict_mode,
                context={
                    "rationale_length": len(rationale.strip()) if rationale else 0,
                },
            )
            self._violations.append(violation)
            return violation
        
        return None
    
    def _check_fact(
        self,
        entry_id: str,
        payload: Any,
    ) -> Optional[PolicyViolation]:
        """Check fact policies."""
        # Check data quality
        data_quality = getattr(payload, 'data_quality', None)
        if data_quality:
            quality_score = getattr(data_quality, 'quality_score', 1.0)
            if quality_score < self.MIN_FACT_QUALITY:
                violation = PolicyViolation(
                    policy=PolicyType.FACT_QUALITY,
                    entry_id=entry_id,
                    lane=LaneType.FACTS,
                    reason=f"Fact quality {quality_score:.2f} below minimum {self.MIN_FACT_QUALITY}",
                    blocked=False,  # Facts are never blocked, only warned
                    context={
                        "quality_score": quality_score,
                        "minimum": self.MIN_FACT_QUALITY,
                    },
                )
                self._violations.append(violation)
                return violation
        
        return None
    
    def enforce_no_silent_success(
        self,
        hypotheses: List[BlackboardEntry],
        facts: List[BlackboardEntry],
    ) -> List[PolicyViolation]:
        """
        Check for silent success conditions.
        
        Story 7.3: Guarantees no "silent success" when evidence insufficient.
        
        Args:
            hypotheses: List of hypothesis entries
            facts: List of fact entries
            
        Returns:
            List of policy violations
        """
        violations = []
        
        # Check each hypothesis
        for hyp in hypotheses:
            violation = self.check_entry(hyp)
            if violation:
                violations.append(violation)
        
        # Check fact grounding
        fact_ids = {f.payload.fact_id for f in facts}
        
        for hyp in hypotheses:
            linked_facts = getattr(hyp.payload, 'linked_facts', []) or []
            ungrounded = [f for f in linked_facts if f not in fact_ids]
            
            if ungrounded:
                violation = PolicyViolation(
                    policy=PolicyType.HYPOTHESIS_GROUNDING,
                    entry_id=hyp.envelope.entry_id,
                    lane=LaneType.HYPOTHESES,
                    reason=f"Hypothesis references {len(ungrounded)} non-existent facts",
                    blocked=self.strict_mode,
                    context={
                        "ungrounded_facts": ungrounded,
                    },
                )
                violations.append(violation)
                self._violations.append(violation)
        
        return violations
    
    def get_violation_log(self, run_id: str = None) -> List[PolicyViolation]:
        """
        Get all policy violations.
        
        Args:
            run_id: Optional filter by run_id
            
        Returns:
            List of violations
        """
        return self._violations.copy()
    
    def get_blocked_count(self) -> int:
        """Get count of blocked writes."""
        return sum(1 for v in self._violations if v.blocked)
    
    def get_warned_count(self) -> int:
        """Get count of warnings."""
        return sum(1 for v in self._violations if not v.blocked)
    
    def clear_log(self) -> None:
        """Clear the violation log."""
        self._violations.clear()
    
    def format_report(self) -> str:
        """Format violations as a report."""
        if not self._violations:
            return "No policy violations recorded."
        
        lines = [
            "Policy Enforcement Report",
            "=" * 30,
            f"Total violations: {len(self._violations)}",
            f"  Blocked: {self.get_blocked_count()}",
            f"  Warned: {self.get_warned_count()}",
            "",
            "Violations:",
        ]
        
        for v in self._violations:
            lines.append(f"  - {v.to_log_entry()}")
        
        return "\n".join(lines)
