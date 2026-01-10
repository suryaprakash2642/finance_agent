"""
Blackboard Constants and Enums (bb.v1)

LOCKED SPECIFICATION - Phase 0
Centralized enums, ACL mappings, and version metadata.
"""

from enum import Enum
from typing import Dict, List


# ============================================================================
# VERSION METADATA
# ============================================================================

SCHEMA_VERSION = "bb.v1"
"""Locked schema version for Phase 0"""

SCHEMA_LOCK_DATE = "2025-12-18"
"""Date when this schema was locked"""


# ============================================================================
# ENUMS - Locked Types
# ============================================================================

class LaneType(str, Enum):
    """Blackboard lane types - locked in Phase 0"""
    FACTS = "facts"
    HYPOTHESES = "hypotheses"
    ATTACKS = "attacks"
    RESOLUTIONS = "resolutions"
    FINAL = "final"


class RoleType(str, Enum):
    """Agent/service roles for ACL enforcement - locked in Phase 0"""
    DETERMINISTIC_ENGINE = "deterministic_engine"
    ANALYST_AGENT = "analyst_agent"
    CRITIC_AGENT = "critic_agent"
    MEDIATOR = "mediator"
    JUDGE = "judge"
    PLATFORM_SERVICE = "platform_service"


class ConsensusState(str, Enum):
    """Final decision states - locked in A2"""
    CONSENSUS = "CONSENSUS"
    WEIGHTED = "WEIGHTED"
    UNRESOLVED = "UNRESOLVED"


class HypothesisStatus(str, Enum):
    """Hypothesis lifecycle status"""
    ACTIVE = "active"
    EXPIRED = "expired"
    ARCHIVED = "archived"


# ============================================================================
# ACL MAPPING - Locked in Phase 0
# ============================================================================

LANE_ACL_MAPPING: Dict[LaneType, List[RoleType]] = {
    LaneType.FACTS: [RoleType.DETERMINISTIC_ENGINE],
    LaneType.HYPOTHESES: [RoleType.ANALYST_AGENT],
    LaneType.ATTACKS: [RoleType.CRITIC_AGENT],
    LaneType.RESOLUTIONS: [RoleType.MEDIATOR],
    LaneType.FINAL: [RoleType.JUDGE],
}
"""
ACL mapping: lane → allowed roles

LOCKED RULE: Any write attempt outside this mapping must be rejected and logged
"""

# Alias for consistency with alternative implementation
WRITE_ACL = LANE_ACL_MAPPING


# ============================================================================
# TTL/STALENESS POLICY CONSTANTS (Story 1.4)
# ============================================================================

DEFAULT_HYPOTHESIS_TTL_ROUNDS: int = 3
"""Default TTL for hypotheses in debate rounds (matches A3 max rounds)"""

DEFAULT_MIN_QUALITY_SCORE: float = 0.5
"""Minimum quality score for facts to be considered fresh"""

BENCHMARK_STALENESS_DAYS: int = 90
"""Days after which benchmark data is considered stale"""

