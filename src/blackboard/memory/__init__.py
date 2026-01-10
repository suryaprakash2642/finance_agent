"""
Persistent Memory Module (memory.v1)

EPIC 8: Persistent Memory + Calibration (Gated Learning)

This module provides outcome-validated learning:
- Outcome feedback ingestion (Story 8.1)
- Pattern library + similarity recall (Story 8.2)
- Decay/forgetting policy (Story 8.3)

KEY PRINCIPLE: Warnings only, no hard overrides (no contamination)
"""

from .feedback import (
    CorrectnessLabel,
    OutcomeFeedback,
    FeedbackStore,
)

from .patterns import (
    Pattern,
    PatternWarning,
    PatternLibrary,
)

from .decay import (
    DecayPolicy,
    DecayResult,
    DecayManager,
)

__all__ = [
    # Feedback (Story 8.1)
    "CorrectnessLabel",
    "OutcomeFeedback",
    "FeedbackStore",
    # Patterns (Story 8.2)
    "Pattern",
    "PatternWarning",
    "PatternLibrary",
    # Decay (Story 8.3)
    "DecayPolicy",
    "DecayResult",
    "DecayManager",
]

__version__ = "memory.v1"
