"""
Debate Orchestrator (debate.v1)

EPIC 4: Adversarial Loop
Story 4.1: Debate Orchestrator (State Machine)

This module provides the state machine for debate rounds:
- Round structure: Analyst → Critic → Mediator
- State transitions with validation
- Integration with termination, metrics, and consensus

LOCKED SPECIFICATION:
- Roles write to their respective blackboard lanes
- Debate always terminates via A3 policy
"""

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from ..constants import ConsensusState
from ..event_store import EventStore
from ..models import HypothesisEntry, AttackEntry, ResolutionEntry
from .models import (
    DebateState,
    DebateRound,
    DebateResult,
    DebateMetrics,
    TerminationReason,
    TerminationPolicy,
    ConsensusConfig,
)
from .termination import TerminationChecker
from .metrics import DebateMetricsCalculator
from .consensus import ConsensusScorer


# Valid state transitions
STATE_TRANSITIONS = {
    DebateState.INITIALIZING: [DebateState.ANALYST_TURN],
    DebateState.ANALYST_TURN: [DebateState.CRITIC_TURN],
    DebateState.CRITIC_TURN: [DebateState.MEDIATOR_TURN],
    DebateState.MEDIATOR_TURN: [
        DebateState.ANALYST_TURN,  # Next round
        DebateState.CONVERGED,
        DebateState.STAGNATED,
        DebateState.TERMINATED,
    ],
    DebateState.CONVERGED: [],
    DebateState.STAGNATED: [],
    DebateState.TERMINATED: [],
}


class DebateOrchestrator:
    """
    State machine for debate rounds.
    
    Story 4.1: Debate Orchestrator
    
    Flow: INITIALIZING → ANALYST → CRITIC → MEDIATOR → (repeat or terminate)
    
    Integrates:
    - Story 4.2: Termination policy (A3)
    - Story 4.3: Metrics calculation
    - Story 4.4: Consensus scoring (A2)
    
    Example:
        >>> orchestrator = DebateOrchestrator(event_store)
        >>> result = orchestrator.execute_debate("run_123")
        >>> print(f"Ended: {result.termination_reason}")
    """
    
    def __init__(
        self,
        event_store: EventStore = None,
        termination_policy: TerminationPolicy = None,
        consensus_config: ConsensusConfig = None,
    ):
        """
        Initialize debate orchestrator.
        
        Args:
            event_store: Event store for blackboard access
            termination_policy: A3 termination policy
            consensus_config: A2 consensus config
        """
        self._store = event_store
        self._termination_checker = TerminationChecker(termination_policy)
        self._metrics_calculator = DebateMetricsCalculator()
        self._consensus_scorer = ConsensusScorer(consensus_config)
        
        # Current debate state
        self._state = DebateState.INITIALIZING
        self._rounds: List[DebateRound] = []
        self._start_time: Optional[datetime] = None
    
    @property
    def state(self) -> DebateState:
        """Get current debate state."""
        return self._state
    
    @property
    def rounds(self) -> List[DebateRound]:
        """Get completed rounds."""
        return self._rounds
    
    def _validate_transition(self, new_state: DebateState) -> bool:
        """Validate state transition is allowed."""
        allowed = STATE_TRANSITIONS.get(self._state, [])
        return new_state in allowed
    
    def _transition_to(self, new_state: DebateState) -> None:
        """Transition to new state."""
        if not self._validate_transition(new_state):
            raise ValueError(
                f"Invalid state transition: {self._state} → {new_state}"
            )
        self._state = new_state
    
    def start_debate(self, run_id: str) -> DebateState:
        """
        Initialize debate and transition to ANALYST_TURN.
        
        Args:
            run_id: Run identifier
            
        Returns:
            New state (ANALYST_TURN)
        """
        self._state = DebateState.INITIALIZING
        self._rounds = []
        self._start_time = datetime.now(timezone.utc)
        
        self._transition_to(DebateState.ANALYST_TURN)
        return self._state
    
    def record_analyst_score(
        self,
        round_number: int,
        score: float,
        confidence: float,
    ) -> DebateRound:
        """
        Record analyst's contribution for current round.
        
        Args:
            round_number: Current round number
            score: Analyst's proposed score
            confidence: Analyst's confidence
            
        Returns:
            Updated DebateRound
        """
        if self._state != DebateState.ANALYST_TURN:
            raise ValueError(f"Not analyst's turn: {self._state}")
        
        # Create or get current round
        if round_number > len(self._rounds):
            self._rounds.append(DebateRound(round_number=round_number))
        
        current = self._rounds[round_number - 1]
        current.analyst_score = score
        current.analyst_confidence = confidence
        
        self._transition_to(DebateState.CRITIC_TURN)
        return current
    
    def record_critic_score(
        self,
        round_number: int,
        score: float,
        confidence: float,
    ) -> DebateRound:
        """
        Record critic's contribution for current round.
        
        Args:
            round_number: Current round number
            score: Critic's counter-score
            confidence: Critic's confidence
            
        Returns:
            Updated DebateRound with gap calculated
        """
        if self._state != DebateState.CRITIC_TURN:
            raise ValueError(f"Not critic's turn: {self._state}")
        
        current = self._rounds[round_number - 1]
        current.critic_score = score
        current.critic_confidence = confidence
        current.gap = current.calculate_gap()
        
        self._transition_to(DebateState.MEDIATOR_TURN)
        return current
    
    def record_resolution(
        self,
        round_number: int,
        convergence_score: float,
        summary: str,
    ) -> DebateRound:
        """
        Record mediator's resolution for current round.
        
        Args:
            round_number: Current round number
            convergence_score: Mediator's convergence assessment
            summary: Resolution summary
            
        Returns:
            Completed DebateRound
        """
        if self._state != DebateState.MEDIATOR_TURN:
            raise ValueError(f"Not mediator's turn: {self._state}")
        
        current = self._rounds[round_number - 1]
        current.convergence_score = convergence_score
        current.resolution_summary = summary
        current.ended_at = datetime.now(timezone.utc)
        
        return current
    
    def check_termination(self) -> Tuple[bool, Optional[TerminationReason]]:
        """
        Check if debate should terminate.
        
        Returns:
            Tuple of (should_terminate, reason)
        """
        if not self._rounds:
            return False, None
        
        current_round = self._rounds[-1]
        
        return self._termination_checker.check_all(
            rounds=self._rounds,
            start_time=self._start_time,
            current_convergence=current_round.convergence_score,
            current_confidence=(
                (current_round.analyst_confidence or 0.5) +
                (current_round.critic_confidence or 0.5)
            ) / 2,
        )
    
    def finalize_round(self) -> Tuple[bool, Optional[TerminationReason]]:
        """
        Finalize current round and determine next state.
        
        Returns:
            Tuple of (terminated, reason)
        """
        if self._state != DebateState.MEDIATOR_TURN:
            raise ValueError(f"Cannot finalize: {self._state}")
        
        should_terminate, reason = self.check_termination()
        
        if should_terminate:
            if reason == TerminationReason.CONVERGENCE_ACHIEVED:
                self._state = DebateState.CONVERGED
            elif reason == TerminationReason.STAGNATION_DETECTED:
                self._state = DebateState.STAGNATED
            else:
                self._state = DebateState.TERMINATED
            return True, reason
        
        # Continue to next round
        self._state = DebateState.ANALYST_TURN
        return False, None
    
    def run_round(
        self,
        round_number: int,
        analyst_score: float,
        analyst_confidence: float,
        critic_score: float,
        critic_confidence: float,
        convergence_score: float,
        resolution_summary: str,
    ) -> Tuple[DebateRound, bool, Optional[TerminationReason]]:
        """
        Execute one full debate round.
        
        Convenience method for running Analyst→Critic→Mediator flow.
        
        Args:
            round_number: Round number
            analyst_score: Analyst's score
            analyst_confidence: Analyst's confidence
            critic_score: Critic's score
            critic_confidence: Critic's confidence
            convergence_score: Mediator's convergence assessment
            resolution_summary: Mediator's summary
            
        Returns:
            Tuple of (round, terminated, reason)
        """
        self.record_analyst_score(round_number, analyst_score, analyst_confidence)
        self.record_critic_score(round_number, critic_score, critic_confidence)
        self.record_resolution(round_number, convergence_score, resolution_summary)
        
        terminated, reason = self.finalize_round()
        return self._rounds[round_number - 1], terminated, reason
    
    def build_result(
        self,
        run_id: str,
        termination_reason: TerminationReason,
        hypotheses: List[HypothesisEntry] = None,
        attacks: List[AttackEntry] = None,
        resolutions: List[ResolutionEntry] = None,
    ) -> DebateResult:
        """
        Build complete debate result.
        
        Args:
            run_id: Run identifier
            termination_reason: Why debate ended
            hypotheses: Optional hypotheses for metrics
            attacks: Optional attacks for metrics
            resolutions: Optional resolutions for metrics
            
        Returns:
            Complete DebateResult
        """
        end_time = datetime.now(timezone.utc)
        
        # Get final scores from last round
        last_round = self._rounds[-1] if self._rounds else None
        final_analyst = last_round.analyst_score if last_round else 50.0
        final_critic = last_round.critic_score if last_round else 50.0
        final_gap = last_round.gap if last_round and last_round.gap else 0.0
        
        # Calculate metrics
        metrics = self._metrics_calculator.calculate(
            self._rounds,
            hypotheses or [],
            attacks or [],
            resolutions or [],
        )
        
        # Calculate consensus (A2)
        analyst_conf = last_round.analyst_confidence if last_round else 0.5
        critic_conf = last_round.critic_confidence if last_round else 0.5
        
        consensus_state, composite_score, composite_confidence, manual_review = (
            self._consensus_scorer.score_all(
                final_analyst,
                analyst_conf,
                final_critic,
                critic_conf,
                metrics.convergence_score,
            )
        )
        
        duration = (end_time - self._start_time).total_seconds()
        
        return DebateResult(
            run_id=run_id,
            state=self._state,
            termination_reason=termination_reason,
            rounds=self._rounds,
            metrics=metrics,
            final_analyst_score=final_analyst,
            final_critic_score=final_critic,
            final_gap=final_gap,
            consensus_state=consensus_state,
            composite_score=composite_score,
            composite_confidence=composite_confidence,
            manual_review_required=manual_review,
            started_at=self._start_time,
            ended_at=end_time,
            duration_seconds=duration,
        )
