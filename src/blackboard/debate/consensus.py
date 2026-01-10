"""
Consensus Scorer (debate.v1)

EPIC 4: Adversarial Loop
Story 4.4: Consensus Scoring Under Disagreement (A2)

This module implements A2 consensus scoring:
- CONSENSUS: Gap < 10
- WEIGHTED: Gap 10-30
- UNRESOLVED: Gap > 30 (triggers manual review)

A2 LOCKED SPECIFICATION:
- Score composition: Base → Adjustments → Overrides → Penalty
- Required outputs: {score, confidence, state, manual_review_required}
"""

from typing import Tuple

from ..constants import ConsensusState
from .models import ConsensusConfig


class ConsensusScorer:
    """
    Determine consensus state per A2 specification.
    
    Story 4.4: Consensus Scoring Under Disagreement
    
    States:
    - CONSENSUS: Gap < 10 points (full agreement)
    - WEIGHTED: Gap 10-30 points (partial agreement)
    - UNRESOLVED: Gap > 30 points (triggers manual review)
    
    Example:
        >>> scorer = ConsensusScorer()
        >>> state = scorer.determine_state(75.0, 40.0)  # gap = 35
        >>> state
        <ConsensusState.UNRESOLVED: 'UNRESOLVED'>
    """
    
    def __init__(self, config: ConsensusConfig = None):
        """
        Initialize consensus scorer.
        
        Args:
            config: Consensus configuration (uses defaults if None)
        """
        self._config = config or ConsensusConfig()
    
    @property
    def config(self) -> ConsensusConfig:
        """Get consensus configuration."""
        return self._config
    
    def calculate_gap(
        self,
        analyst_score: float,
        critic_score: float,
    ) -> float:
        """
        Calculate gap between analyst and critic.
        
        Args:
            analyst_score: Analyst's score (0-100)
            critic_score: Critic's score (0-100)
            
        Returns:
            Absolute gap
        """
        return abs(analyst_score - critic_score)
    
    def determine_state(
        self,
        analyst_score: float,
        critic_score: float,
    ) -> ConsensusState:
        """
        Map gap to consensus state.
        
        A2 Specification:
        - Gap < 10 → CONSENSUS
        - Gap 10-30 → WEIGHTED
        - Gap > 30 → UNRESOLVED
        
        Args:
            analyst_score: Analyst's score
            critic_score: Critic's score
            
        Returns:
            ConsensusState enum value
        """
        gap = self.calculate_gap(analyst_score, critic_score)
        
        if gap < self._config.consensus_gap_threshold:
            return ConsensusState.CONSENSUS
        elif gap <= self._config.weighted_gap_threshold:
            return ConsensusState.WEIGHTED
        else:
            return ConsensusState.UNRESOLVED
    
    def calculate_final_score(
        self,
        analyst_score: float,
        analyst_confidence: float,
        critic_score: float,
        critic_confidence: float,
        state: ConsensusState,
    ) -> float:
        """
        Calculate composite score per A2 specification.
        
        Score composition:
        - CONSENSUS: Simple average
        - WEIGHTED: Confidence-weighted average
        - UNRESOLVED: Conservative (lower) + penalty
        
        Args:
            analyst_score: Analyst's score
            analyst_confidence: Analyst's confidence
            critic_score: Critic's score
            critic_confidence: Critic's confidence
            state: Determined consensus state
            
        Returns:
            Final composite score
        """
        if state == ConsensusState.CONSENSUS:
            # Average when in agreement
            return (analyst_score + critic_score) / 2.0
        
        elif state == ConsensusState.WEIGHTED:
            # Confidence-weighted average
            total_confidence = analyst_confidence + critic_confidence
            if total_confidence == 0:
                return (analyst_score + critic_score) / 2.0
            
            weighted = (
                analyst_score * analyst_confidence +
                critic_score * critic_confidence
            ) / total_confidence
            return weighted
        
        else:  # UNRESOLVED
            # Conservative: take lower score and apply penalty
            base = min(analyst_score, critic_score)
            return max(0.0, base - self._config.unresolved_penalty)
    
    def calculate_final_confidence(
        self,
        analyst_confidence: float,
        critic_confidence: float,
        state: ConsensusState,
        convergence_score: float = 0.5,
    ) -> float:
        """
        Calculate composite confidence.
        
        A2: Confidence incorporates data quality + debate convergence
        
        Args:
            analyst_confidence: Analyst's confidence
            critic_confidence: Critic's confidence
            state: Consensus state
            convergence_score: Debate convergence
            
        Returns:
            Composite confidence 0-1
        """
        # Base confidence from agents
        avg_confidence = (analyst_confidence + critic_confidence) / 2.0
        
        # Adjust based on state
        if state == ConsensusState.CONSENSUS:
            state_multiplier = 1.0
        elif state == ConsensusState.WEIGHTED:
            state_multiplier = 0.85
        else:  # UNRESOLVED
            state_multiplier = 0.6
        
        # Incorporate convergence
        convergence_factor = 0.5 + (convergence_score * 0.5)
        
        final = avg_confidence * state_multiplier * convergence_factor
        return min(1.0, max(0.0, final))
    
    def check_manual_review_trigger(
        self,
        state: ConsensusState,
        gap: float,
    ) -> bool:
        """
        Check if manual review should be triggered.
        
        A1: Gap > 30 after max rounds triggers review
        
        Args:
            state: Consensus state
            gap: Final gap between scores
            
        Returns:
            True if manual review required
        """
        # UNRESOLVED always triggers
        if state == ConsensusState.UNRESOLVED:
            return True
        
        # Also trigger if gap exceeds threshold even in WEIGHTED
        return gap > self._config.weighted_gap_threshold
    
    def score_all(
        self,
        analyst_score: float,
        analyst_confidence: float,
        critic_score: float,
        critic_confidence: float,
        convergence_score: float = 0.5,
    ) -> Tuple[ConsensusState, float, float, bool]:
        """
        Calculate all A2 outputs at once.
        
        Args:
            analyst_score: Analyst's score
            analyst_confidence: Analyst's confidence
            critic_score: Critic's score
            critic_confidence: Critic's confidence
            convergence_score: Debate convergence
            
        Returns:
            Tuple of (state, score, confidence, manual_review_required)
        """
        state = self.determine_state(analyst_score, critic_score)
        
        score = self.calculate_final_score(
            analyst_score,
            analyst_confidence,
            critic_score,
            critic_confidence,
            state,
        )
        
        confidence = self.calculate_final_confidence(
            analyst_confidence,
            critic_confidence,
            state,
            convergence_score,
        )
        
        gap = self.calculate_gap(analyst_score, critic_score)
        manual_review = self.check_manual_review_trigger(state, gap)
        
        return state, score, confidence, manual_review
