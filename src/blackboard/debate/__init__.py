"""
Debate Module (debate.v1)

EPIC 4: Adversarial Loop (Debate, Termination, Consensus)
Sprints 6-7

This module provides the adversarial debate framework:
- State machine orchestration (Analyst→Critic→Mediator)
- Termination policies (A3: max rounds, timeout, convergence, stagnation)
- Convergence and debate quality metrics
- Consensus scoring (A2: CONSENSUS|WEIGHTED|UNRESOLVED)
- Manual review packet assembly (A1 triggers)

LOCKED SPECIFICATIONS (Phase 0):
- A1: Gap > 30 after 3 rounds → manual review
- A2: Score composition follows locked model
- A3: Max 3 rounds, 30s timeout, convergence/stagnation stops
"""

from .models import (
    # Enums
    DebateState,
    TerminationReason,
    # Round/Metrics
    DebateRound,
    DebateMetrics,
    DebateResult,
    # Configuration
    TerminationPolicy,
    ConsensusConfig,
    # Manual Review (A1)
    ManualReviewTrigger,
    ManualReviewTriggerType,
    ManualReviewPacket,
)

from .orchestrator import (
    DebateOrchestrator,
)

from .termination import (
    TerminationChecker,
)

from .metrics import (
    DebateMetricsCalculator,
)

from .consensus import (
    ConsensusScorer,
)

from .manual_review import (
    ManualReviewPacketAssembler,
)

__all__ = [
    # Enums
    "DebateState",
    "TerminationReason",
    # Round/Metrics
    "DebateRound",
    "DebateMetrics",
    "DebateResult",
    # Configuration
    "TerminationPolicy",
    "ConsensusConfig",
    # Manual Review (A1)
    "ManualReviewTrigger",
    "ManualReviewTriggerType",
    "ManualReviewPacket",
    # Orchestrator
    "DebateOrchestrator",
    # Termination
    "TerminationChecker",
    # Metrics
    "DebateMetricsCalculator",
    # Consensus
    "ConsensusScorer",
    # Manual Review
    "ManualReviewPacketAssembler",
]

__version__ = "debate.v1"
