"""
Override Tracer (correlation.v1)

EPIC 5: Forensic Overrides
Story 5.3: Override Traceability Standard

This module provides full traceability for every override:
- rule_id
- triggering facts
- thresholds
- impact
- evidence refs
"""

from typing import Any, Dict, List

from ..models import OverrideRecord
from .models import (
    CorrelationRule,
    OverrideTrace,
    CorrelationResult,
)


class OverrideTracer:
    """
    Generate traceable override records.
    
    Story 5.3: Override Traceability Standard.
    
    Converts internal OverrideTrace to blackboard OverrideRecord format.
    
    Example:
        >>> tracer = OverrideTracer()
        >>> records = tracer.traces_to_records(result.traces)
    """
    
    def trace_to_record(self, trace: OverrideTrace) -> OverrideRecord:
        """
        Convert OverrideTrace to OverrideRecord.
        
        Args:
            trace: Internal override trace
            
        Returns:
            Blackboard-compatible OverrideRecord
        """
        # Build trigger facts list from trace
        trigger_facts = [
            f["fact_key"] for f in trace.triggering_facts
        ]
        
        return OverrideRecord(
            rule_id=trace.rule_id,
            trigger_facts=trigger_facts,
            impact=trace.impact,
            evidence_refs=trace.evidence_refs,
        )
    
    def traces_to_records(
        self,
        traces: List[OverrideTrace],
    ) -> List[OverrideRecord]:
        """
        Convert multiple traces to records.
        
        Args:
            traces: List of override traces
            
        Returns:
            List of OverrideRecords
        """
        return [self.trace_to_record(t) for t in traces]
    
    def result_to_records(
        self,
        result: CorrelationResult,
    ) -> List[OverrideRecord]:
        """
        Extract all override records from a correlation result.
        
        Args:
            result: Correlation engine result
            
        Returns:
            List of OverrideRecords
        """
        return self.traces_to_records(result.traces)
    
    def format_trace_summary(self, trace: OverrideTrace) -> str:
        """
        Format a trace as human-readable summary.
        
        Args:
            trace: Override trace
            
        Returns:
            Formatted summary string
        """
        lines = [
            f"Rule: {trace.rule_id} - {trace.rule_name}",
            f"  Severity: {trace.severity.value}",
            f"  Action: {trace.action.value}",
            f"  Impact: {trace.impact}",
            f"  Score: {trace.score_before:.1f} → {trace.score_after:.1f} (Δ{trace.score_delta:+.1f})",
        ]
        
        if trace.triggering_facts:
            facts_str = ", ".join(
                f"{f['fact_key']}={f['value']}"
                for f in trace.triggering_facts
            )
            lines.append(f"  Facts: {facts_str}")
        
        if trace.thresholds:
            thresh_str = ", ".join(
                f"{k}>{v}" for k, v in trace.thresholds.items()
            )
            lines.append(f"  Thresholds: {thresh_str}")
        
        return "\n".join(lines)
    
    def format_result_summary(self, result: CorrelationResult) -> str:
        """
        Format full result as summary.
        
        Args:
            result: Correlation engine result
            
        Returns:
            Formatted summary
        """
        lines = [
            "=== Correlation Engine Result ===",
            f"Original Score: {result.original_score:.1f}",
            f"Final Score: {result.final_score:.1f}",
            f"Total Impact: {result.total_impact:+.1f}",
            f"Rules Evaluated: {result.rules_evaluated}",
            f"Rules Fired: {result.rules_fired}",
        ]
        
        if result.traces:
            lines.append("\nOverrides Applied:")
            for i, trace in enumerate(result.traces, 1):
                lines.append(f"\n[{i}] {self.format_trace_summary(trace)}")
        else:
            lines.append("\nNo overrides applied.")
        
        return "\n".join(lines)
