"""
Manual Review Packet Assembler (debate.v1)

EPIC 4: Adversarial Loop
Story 4.5: Manual Review Packet Assembly (A1)

This module assembles A1 manual review packets when triggers fire:
- Gap trigger: Analyst vs Critic gap > 30 after max rounds
- Evidence trigger: Critical claim with < 2 unique sources
- Anomaly trigger: Metric > 3σ from benchmark

A1 SPECIFICATION:
- Output includes manual_review_required boolean
- Packet contains: what happened + why + evidence
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from ..models import HypothesisEntry, FactEntry
from .models import (
    ManualReviewTrigger,
    ManualReviewTriggerType,
    ManualReviewPacket,
    DebateResult,
)


class ManualReviewPacketAssembler:
    """
    Assemble A1 manual review packets.
    
    Story 4.5: Manual Review Packet Assembly
    
    Collects triggers from:
    - Gap trigger (A1 spec)
    - Evidence trigger (critical claims)
    - Anomaly trigger (benchmark deviations)
    
    Example:
        >>> assembler = ManualReviewPacketAssembler()
        >>> triggers = assembler.collect_all_triggers(debate_result, hypotheses, facts)
        >>> if triggers:
        ...     packet = assembler.assemble_packet("run_123", triggers, debate_result)
    """
    
    def __init__(
        self,
        gap_threshold: float = 30.0,
        evidence_threshold: int = 2,
        anomaly_sigma: float = 3.0,
    ):
        """
        Initialize assembler with A1 thresholds.
        
        Args:
            gap_threshold: Gap above which triggers review (A1: 30)
            evidence_threshold: Min evidence for critical claims (A1: 2)
            anomaly_sigma: Std devs for anomaly detection (A1: 3σ)
        """
        self._gap_threshold = gap_threshold
        self._evidence_threshold = evidence_threshold
        self._anomaly_sigma = anomaly_sigma
    
    def collect_gap_trigger(
        self,
        final_gap: float,
        rounds_completed: int,
        max_rounds: int = 3,
    ) -> Optional[ManualReviewTrigger]:
        """
        Check for gap trigger.
        
        A1: Gap > 30 after max 3 rounds
        
        Args:
            final_gap: Final gap between analyst and critic
            rounds_completed: Number of rounds completed
            max_rounds: Maximum allowed rounds
            
        Returns:
            ManualReviewTrigger if fired, None otherwise
        """
        if final_gap > self._gap_threshold and rounds_completed >= max_rounds:
            return ManualReviewTrigger(
                trigger_type=ManualReviewTriggerType.GAP,
                reason=(
                    f"Score gap of {final_gap:.1f} exceeds threshold "
                    f"({self._gap_threshold}) after {rounds_completed} rounds"
                ),
                threshold=self._gap_threshold,
                actual_value=final_gap,
                evidence={
                    "rounds_completed": rounds_completed,
                    "max_rounds": max_rounds,
                    "gap": final_gap,
                },
            )
        return None
    
    def collect_evidence_triggers(
        self,
        hypotheses: List[HypothesisEntry],
        critical_keywords: List[str] = None,
    ) -> List[ManualReviewTrigger]:
        """
        Check for evidence triggers.
        
        A1: Critical flag with < 2 unique evidence sources
        
        Args:
            hypotheses: All hypotheses from debate
            critical_keywords: Keywords indicating critical claims
            
        Returns:
            List of evidence triggers (may be empty)
        """
        if critical_keywords is None:
            critical_keywords = [
                "critical", "red flag", "fraud", "material weakness",
                "going concern", "high risk", "severe",
            ]
        
        triggers = []
        
        for h in hypotheses:
            claim_lower = h.payload.claim.lower()
            
            # Check if critical claim
            is_critical = any(kw in claim_lower for kw in critical_keywords)
            
            if is_critical:
                evidence_count = len(h.payload.evidence_refs)
                if evidence_count < self._evidence_threshold:
                    triggers.append(ManualReviewTrigger(
                        trigger_type=ManualReviewTriggerType.EVIDENCE,
                        reason=(
                            f"Critical claim '{h.payload.hypothesis_id}' has only "
                            f"{evidence_count} evidence source(s), requires {self._evidence_threshold}"
                        ),
                        threshold=float(self._evidence_threshold),
                        actual_value=float(evidence_count),
                        evidence={
                            "hypothesis_id": h.payload.hypothesis_id,
                            "claim": h.payload.claim[:100],
                            "evidence_refs": h.payload.evidence_refs,
                        },
                    ))
        
        return triggers
    
    def collect_anomaly_triggers(
        self,
        facts: List[FactEntry],
        benchmark_means: Dict[str, float] = None,
        benchmark_stds: Dict[str, float] = None,
    ) -> List[ManualReviewTrigger]:
        """
        Check for anomaly triggers.
        
        A1: Metric > 3σ from industry benchmark
        
        Args:
            facts: All facts from run
            benchmark_means: Mean values by metric key
            benchmark_stds: Std dev values by metric key
            
        Returns:
            List of anomaly triggers (may be empty)
        """
        if not benchmark_means or not benchmark_stds:
            return []
        
        triggers = []
        
        for f in facts:
            key = f.payload.key
            value = f.payload.value
            
            # Skip non-numeric values
            if not isinstance(value, (int, float)):
                continue
            
            if key in benchmark_means and key in benchmark_stds:
                mean = benchmark_means[key]
                std = benchmark_stds[key]
                
                if std > 0:
                    z_score = abs(value - mean) / std
                    if z_score > self._anomaly_sigma:
                        triggers.append(ManualReviewTrigger(
                            trigger_type=ManualReviewTriggerType.ANOMALY,
                            reason=(
                                f"Metric '{key}' value {value:.2f} is "
                                f"{z_score:.1f}σ from benchmark (>{self._anomaly_sigma}σ threshold)"
                            ),
                            threshold=self._anomaly_sigma,
                            actual_value=z_score,
                            evidence={
                                "fact_id": f.payload.fact_id,
                                "metric_key": key,
                                "value": value,
                                "benchmark_mean": mean,
                                "benchmark_std": std,
                                "z_score": z_score,
                            },
                        ))
        
        return triggers
    
    def collect_all_triggers(
        self,
        debate_result: DebateResult,
        hypotheses: List[HypothesisEntry] = None,
        facts: List[FactEntry] = None,
        benchmark_means: Dict[str, float] = None,
        benchmark_stds: Dict[str, float] = None,
    ) -> List[ManualReviewTrigger]:
        """
        Collect all A1 triggers.
        
        Args:
            debate_result: Completed debate result
            hypotheses: Optional hypotheses for evidence check
            facts: Optional facts for anomaly check
            benchmark_means: Optional benchmark means
            benchmark_stds: Optional benchmark stds
            
        Returns:
            List of all fired triggers
        """
        triggers = []
        
        # Gap trigger
        gap_trigger = self.collect_gap_trigger(
            debate_result.final_gap,
            len(debate_result.rounds),
        )
        if gap_trigger:
            triggers.append(gap_trigger)
        
        # Evidence triggers
        if hypotheses:
            triggers.extend(self.collect_evidence_triggers(hypotheses))
        
        # Anomaly triggers
        if facts and benchmark_means:
            triggers.extend(self.collect_anomaly_triggers(
                facts, benchmark_means, benchmark_stds
            ))
        
        return triggers
    
    def assemble_packet(
        self,
        run_id: str,
        triggers: List[ManualReviewTrigger],
        debate_result: Optional[DebateResult] = None,
    ) -> ManualReviewPacket:
        """
        Assemble complete manual review packet.
        
        A1: what happened + why + evidence
        
        Args:
            run_id: Run identifier
            triggers: All fired triggers
            debate_result: Optional debate result for context
            
        Returns:
            Complete ManualReviewPacket
        """
        # Aggregate evidence
        evidence_summary: Dict[str, Any] = {
            "trigger_count": len(triggers),
            "trigger_types": [t.trigger_type.value for t in triggers],
        }
        
        for trigger in triggers:
            evidence_summary[f"{trigger.trigger_type.value}_evidence"] = trigger.evidence
        
        # Generate what happened
        trigger_types = set(t.trigger_type.value for t in triggers)
        what_happened = self._generate_what_happened(trigger_types, debate_result)
        
        # Generate why triggered
        why_triggered = self._generate_why_triggered(triggers)
        
        # Generate debate summary
        debate_summary = None
        if debate_result:
            debate_summary = (
                f"Debate ran {debate_result.metrics.total_rounds} rounds. "
                f"Final gap: {debate_result.final_gap:.1f}, "
                f"Convergence: {debate_result.metrics.convergence_score:.2f}, "
                f"State: {debate_result.consensus_state.value}"
            )
        
        # Generate recommendation
        recommendation = self._generate_recommendation(triggers)
        
        # Determine severity
        severity = self._determine_severity(triggers)
        
        return ManualReviewPacket(
            run_id=run_id,
            triggers=triggers,
            what_happened=what_happened,
            why_triggered=why_triggered,
            evidence_summary=evidence_summary,
            debate_summary=debate_summary,
            recommendation=recommendation,
            severity=severity,
        )
    
    def _generate_what_happened(
        self,
        trigger_types: set,
        debate_result: Optional[DebateResult],
    ) -> str:
        """Generate executive summary of what happened."""
        parts = []
        
        if "gap" in trigger_types:
            parts.append("Analyst and Critic failed to reach consensus")
        if "evidence" in trigger_types:
            parts.append("Critical claims lack sufficient evidence")
        if "anomaly" in trigger_types:
            parts.append("Metrics deviate significantly from benchmarks")
        
        summary = ". ".join(parts) + "."
        
        if debate_result:
            summary += f" Debate ended with state: {debate_result.consensus_state.value}."
        
        return summary
    
    def _generate_why_triggered(self, triggers: List[ManualReviewTrigger]) -> str:
        """Generate detailed explanation of why review needed."""
        reasons = [f"• {t.reason}" for t in triggers]
        return "\n".join(reasons)
    
    def _generate_recommendation(
        self,
        triggers: List[ManualReviewTrigger],
    ) -> str:
        """Generate recommended next steps."""
        recommendations = []
        
        trigger_types = {t.trigger_type for t in triggers}
        
        if ManualReviewTriggerType.GAP in trigger_types:
            recommendations.append("Review analyst and critic positions to identify root cause of disagreement")
        
        if ManualReviewTriggerType.EVIDENCE in trigger_types:
            recommendations.append("Gather additional evidence sources for critical claims")
        
        if ManualReviewTriggerType.ANOMALY in trigger_types:
            recommendations.append("Investigate anomalous metrics and validate data sources")
        
        if not recommendations:
            recommendations.append("Review triggers and determine appropriate action")
        
        return "; ".join(recommendations) + "."
    
    def _determine_severity(
        self,
        triggers: List[ManualReviewTrigger],
    ) -> str:
        """Determine severity based on triggers."""
        trigger_types = {t.trigger_type for t in triggers}
        
        # Multiple trigger types = high severity
        if len(trigger_types) >= 2:
            return "high"
        
        # Anomaly alone = critical (data integrity)
        if ManualReviewTriggerType.ANOMALY in trigger_types:
            return "critical"
        
        # Gap alone = medium
        if ManualReviewTriggerType.GAP in trigger_types:
            return "medium"
        
        # Evidence alone = low (can be remedied)
        return "low"
