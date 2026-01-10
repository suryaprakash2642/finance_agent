"""
Termination Checker (debate.v1)

EPIC 4: Adversarial Loop
Story 4.2: Termination Policy Implementation (A3)

This module implements A3 termination policy:
- Max rounds = 3
- Hard time cap = 30s
- Convergence early stop
- Stagnation detection

LOCKED A3 SPECIFICATION:
- Always terminates (bounded behavior guaranteed)
- Records termination reason for audit
"""

from datetime import datetime, timezone
from typing import List, Optional, Tuple

from .models import (
    DebateRound,
    TerminationPolicy,
    TerminationReason,
)


class TerminationChecker:
    """
    Implements A3 termination policy.
    
    Story 4.2: Termination Policy Implementation
    
    Guarantees debate always terminates via:
    1. Max rounds (3) - hard cap
    2. Timeout (30s) - hard time limit
    3. Convergence - early stop when agreement reached
    4. Stagnation - stop when no progress
    
    Example:
        >>> checker = TerminationChecker()
        >>> should_stop, reason = checker.check_all(rounds, start_time)
        >>> if should_stop:
        ...     print(f"Terminating: {reason}")
    """
    
    def __init__(self, policy: TerminationPolicy = None):
        """
        Initialize termination checker.
        
        Args:
            policy: Termination policy config (uses A3 defaults if None)
        """
        self._policy = policy or TerminationPolicy()
    
    @property
    def config(self) -> TerminationPolicy:
        """Get termination policy configuration."""
        return self._policy
    
    def check_max_rounds(self, current_round: int) -> bool:
        """
        Check if max rounds reached.
        
        Args:
            current_round: Current round number (1-indexed)
            
        Returns:
            True if max rounds reached
        """
        return current_round >= self._policy.max_rounds
    
    def check_timeout(self, start_time: datetime) -> bool:
        """
        Check if timeout exceeded.
        
        Args:
            start_time: When debate started
            
        Returns:
            True if timeout exceeded
        """
        now = datetime.now(timezone.utc)
        elapsed = (now - start_time).total_seconds()
        return elapsed >= self._policy.timeout_seconds
    
    def check_convergence(
        self,
        convergence_score: float,
        confidence: float,
    ) -> bool:
        """
        Check if convergence threshold met.
        
        A3: Early stop when convergence ≥ threshold AND confidence ≥ threshold
        
        Args:
            convergence_score: Current convergence (0-1)
            confidence: Current confidence (0-1)
            
        Returns:
            True if convergence achieved
        """
        return (
            convergence_score >= self._policy.convergence_threshold
            and confidence >= self._policy.min_confidence_threshold
        )
    
    def check_stagnation(self, rounds: List[DebateRound]) -> bool:
        """
        Check if debate has stagnated.
        
        A3: No meaningful delta across two rounds
        
        Args:
            rounds: List of completed debate rounds
            
        Returns:
            True if stagnation detected
        """
        if len(rounds) < 2:
            return False
        
        # Get gap values from last two rounds
        last_gap = rounds[-1].gap
        prev_gap = rounds[-2].gap
        
        if last_gap is None or prev_gap is None:
            return False
        
        # Stagnation if gap change is minimal
        delta = abs(last_gap - prev_gap)
        return delta < self._policy.stagnation_delta_threshold
    
    def check_early_consensus(
        self,
        analyst_score: float,
        critic_score: float,
        consensus_gap_threshold: float = 10.0,
    ) -> bool:
        """
        Check if early consensus reached.
        
        Args:
            analyst_score: Analyst's score
            critic_score: Critic's score
            consensus_gap_threshold: Gap below which = consensus
            
        Returns:
            True if consensus achieved
        """
        gap = abs(analyst_score - critic_score)
        return gap < consensus_gap_threshold
    
    def check_all(
        self,
        rounds: List[DebateRound],
        start_time: datetime,
        current_convergence: float = 0.0,
        current_confidence: float = 0.0,
    ) -> Tuple[bool, Optional[TerminationReason]]:
        """
        Run all termination checks.
        
        Order (first match wins):
        1. Timeout (highest priority - resource protection)
        2. Max rounds
        3. Stagnation
        4. Convergence
        
        Args:
            rounds: Completed debate rounds
            start_time: When debate started
            current_convergence: Latest convergence score
            current_confidence: Latest confidence
            
        Returns:
            Tuple of (should_terminate, reason)
        """
        current_round = len(rounds)
        
        # Check 1: Timeout (resource protection)
        if self.check_timeout(start_time):
            return True, TerminationReason.TIMEOUT
        
        # Check 2: Max rounds
        if self.check_max_rounds(current_round):
            return True, TerminationReason.MAX_ROUNDS_REACHED
        
        # Check 3: Stagnation
        if self.check_stagnation(rounds):
            return True, TerminationReason.STAGNATION_DETECTED
        
        # Check 4: Convergence
        if self.check_convergence(current_convergence, current_confidence):
            return True, TerminationReason.CONVERGENCE_ACHIEVED
        
        return False, None
    
    def get_remaining_time(self, start_time: datetime) -> float:
        """
        Get remaining time before timeout.
        
        Args:
            start_time: When debate started
            
        Returns:
            Remaining seconds (0 if timeout)
        """
        now = datetime.now(timezone.utc)
        elapsed = (now - start_time).total_seconds()
        remaining = self._policy.timeout_seconds - elapsed
        return max(0.0, remaining)
    
    def get_remaining_rounds(self, current_round: int) -> int:
        """
        Get remaining rounds.
        
        Args:
            current_round: Current round number
            
        Returns:
            Remaining rounds (0 if at max)
        """
        remaining = self._policy.max_rounds - current_round
        return max(0, remaining)
