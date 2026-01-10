"""
Debate Metrics Calculator (debate.v1)

EPIC 4: Adversarial Loop
Story 4.3: Convergence + Debate Quality Metrics (+ trajectory)

This module calculates:
- Convergence score (gap reduction over rounds)
- Debate quality (evidence density)
- Trajectory (gap values per round)

A3 REQUIREMENT: Store trajectory of gaps per round.
"""

from typing import List, Optional

from ..models import HypothesisEntry, AttackEntry, ResolutionEntry
from .models import DebateRound, DebateMetrics


class DebateMetricsCalculator:
    """
    Calculate convergence and quality metrics.
    
    Story 4.3: Convergence + Debate Quality Metrics
    
    Example:
        >>> calculator = DebateMetricsCalculator()
        >>> metrics = calculator.calculate(rounds, hypotheses, attacks, resolutions)
        >>> print(f"Trajectory: {metrics.trajectory}")
        [45, 32, 30]
    """
    
    def calculate_convergence(self, rounds: List[DebateRound]) -> float:
        """
        Calculate convergence score based on gap reduction.
        
        Formula: 1 - (final_gap / initial_gap)
        Clamped to [0, 1]
        
        Higher = more convergence = better agreement
        
        Args:
            rounds: List of completed debate rounds
            
        Returns:
            Convergence score 0-1
        """
        if not rounds:
            return 0.0
        
        trajectory = self.build_trajectory(rounds)
        if not trajectory:
            return 0.0
        
        initial_gap = trajectory[0]
        final_gap = trajectory[-1]
        
        # Avoid division by zero
        if initial_gap == 0:
            return 1.0  # Perfect agreement from start
        
        # Reduction ratio
        reduction = 1.0 - (final_gap / initial_gap)
        
        # Clamp to [0, 1]
        return max(0.0, min(1.0, reduction))
    
    def calculate_debate_quality(
        self,
        hypotheses: List[HypothesisEntry],
        attacks: List[AttackEntry],
        resolutions: List[ResolutionEntry],
    ) -> float:
        """
        Calculate debate quality based on evidence density.
        
        Factors:
        - Average evidence refs per hypothesis
        - Attack coverage (fraction of hypotheses attacked)
        - Resolution completeness
        
        Args:
            hypotheses: All hypotheses in debate
            attacks: All attacks in debate
            resolutions: All resolutions in debate
            
        Returns:
            Quality score 0-1
        """
        if not hypotheses:
            return 0.0
        
        # Factor 1: Evidence density (0-1)
        avg_evidence = self._calculate_avg_evidence(hypotheses)
        evidence_score = min(1.0, avg_evidence / 3.0)  # 3+ refs = perfect
        
        # Factor 2: Attack coverage (0-1)
        attack_coverage = self._calculate_attack_coverage(hypotheses, attacks)
        
        # Factor 3: Resolution rate (0-1)
        resolution_rate = self._calculate_resolution_rate(attacks, resolutions)
        
        # Weighted combination
        quality = (
            0.4 * evidence_score +
            0.3 * attack_coverage +
            0.3 * resolution_rate
        )
        
        return quality
    
    def _calculate_avg_evidence(
        self,
        hypotheses: List[HypothesisEntry],
    ) -> float:
        """Calculate average evidence refs per hypothesis."""
        if not hypotheses:
            return 0.0
        
        total_refs = sum(
            len(h.payload.evidence_refs)
            for h in hypotheses
        )
        return total_refs / len(hypotheses)
    
    def _calculate_attack_coverage(
        self,
        hypotheses: List[HypothesisEntry],
        attacks: List[AttackEntry],
    ) -> float:
        """Calculate fraction of hypotheses that were attacked."""
        if not hypotheses:
            return 0.0
        
        attacked_ids = {a.payload.target_hypothesis_id for a in attacks}
        hypothesis_ids = {h.payload.hypothesis_id for h in hypotheses}
        
        covered = len(attacked_ids & hypothesis_ids)
        return covered / len(hypothesis_ids)
    
    def _calculate_resolution_rate(
        self,
        attacks: List[AttackEntry],
        resolutions: List[ResolutionEntry],
    ) -> float:
        """Calculate fraction of attacks that were resolved."""
        if not attacks:
            return 1.0  # No attacks = nothing to resolve
        
        # Count resolved items across all resolutions
        resolved_count = sum(
            len(r.payload.resolved_items)
            for r in resolutions
        )
        
        return min(1.0, resolved_count / len(attacks))
    
    def build_trajectory(self, rounds: List[DebateRound]) -> List[float]:
        """
        Extract gap values per round.
        
        A3 Requirement: trajectory list [45, 32, 30]
        
        Args:
            rounds: List of completed debate rounds
            
        Returns:
            List of gap values
        """
        trajectory = []
        for r in rounds:
            gap = r.gap if r.gap is not None else r.calculate_gap()
            trajectory.append(gap)
        return trajectory
    
    def calculate(
        self,
        rounds: List[DebateRound],
        hypotheses: List[HypothesisEntry] = None,
        attacks: List[AttackEntry] = None,
        resolutions: List[ResolutionEntry] = None,
    ) -> DebateMetrics:
        """
        Calculate all debate metrics.
        
        Args:
            rounds: Completed debate rounds
            hypotheses: Optional hypotheses for quality calc
            attacks: Optional attacks for quality calc
            resolutions: Optional resolutions for quality calc
            
        Returns:
            Complete DebateMetrics
        """
        hypotheses = hypotheses or []
        attacks = attacks or []
        resolutions = resolutions or []
        
        convergence = self.calculate_convergence(rounds)
        quality = self.calculate_debate_quality(hypotheses, attacks, resolutions)
        trajectory = self.build_trajectory(rounds)
        
        return DebateMetrics(
            convergence_score=convergence,
            debate_quality=quality,
            trajectory=trajectory,
            total_rounds=len(rounds),
            avg_evidence_per_hypothesis=self._calculate_avg_evidence(hypotheses),
            attack_coverage=self._calculate_attack_coverage(hypotheses, attacks),
            resolution_rate=self._calculate_resolution_rate(attacks, resolutions),
        )
