"""
Blackboard Validation Logic (bb.v1)

Active enforcement of ACL rules and referential integrity.
Foundation for Story 1.3 — Write ACL Enforcement.
"""

from typing import TYPE_CHECKING

from .constants import LANE_ACL_MAPPING
from .exceptions import ACLViolation

if TYPE_CHECKING:
    from .models import BlackboardEnvelope


def enforce_write_acl(envelope: "BlackboardEnvelope") -> None:
    """
    Enforce write ACL rules per locked specification.
    
    LOCKED RULE (Phase 0):
    - Facts lane: only deterministic_engine
    - Hypotheses lane: only analyst_agent
    - Attacks lane: only critic_agent
    - Resolutions lane: only mediator
    - Final lane: only judge
    
    Args:
        envelope: The blackboard envelope to validate
        
    Raises:
        ACLViolation: If the role cannot write to the specified lane
        
    Example:
        >>> envelope = BlackboardEnvelope(
        ...     lane=LaneType.FACTS,
        ...     role=RoleType.ANALYST_AGENT,  # Wrong!
        ...     ...
        ... )
        >>> enforce_write_acl(envelope)
        ACLViolation: Write blocked: role=analyst_agent cannot write lane=facts...
    """
    allowed_roles = LANE_ACL_MAPPING.get(envelope.lane, [])
    
    if envelope.role not in allowed_roles:
        raise ACLViolation(
            f"Write blocked: role={envelope.role.value} cannot write "
            f"lane={envelope.lane.value}. "
            f"Allowed roles: {[r.value for r in allowed_roles]}"
        )


def validate_envelope(envelope: "BlackboardEnvelope") -> None:
    """
    Run all envelope-level validations.
    
    Currently includes:
    - ACL enforcement
    
    Future expansions (Story 1.3+):
    - TTL/staleness checks
    - Version sequence validation
    - Timestamp ordering
    
    Args:
        envelope: The blackboard envelope to validate
        
    Raises:
        ACLViolation: If ACL rules are violated
    """
    enforce_write_acl(envelope)
