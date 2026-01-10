"""
Production Ops Module (ops.v1)

EPIC 7: Production Ops (Observability, SLA, Safety)

This module provides production operations support:
- Run timeline tracing (Story 7.1)
- Error handling + safe fallback modes (Story 7.2)
- Policy enforcement (Story 7.3)
"""

from .timeline import (
    TimelineEvent,
    RunTimeline,
    TimelineTracer,
)

from .fallback import (
    FallbackMode,
    FallbackResult,
    SafeFallbackHandler,
)

from .policy import (
    PolicyType,
    PolicyViolation,
    PolicyEnforcer,
)

__all__ = [
    # Timeline (Story 7.1)
    "TimelineEvent",
    "RunTimeline",
    "TimelineTracer",
    # Fallback (Story 7.2)
    "FallbackMode",
    "FallbackResult",
    "SafeFallbackHandler",
    # Policy (Story 7.3)
    "PolicyType",
    "PolicyViolation",
    "PolicyEnforcer",
]

__version__ = "ops.v1"
