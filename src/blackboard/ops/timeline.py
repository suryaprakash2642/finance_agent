"""
Run Timeline Tracer (ops.v1)

EPIC 7: Production Ops
Story 7.1: Run Timeline Trace

This module provides end-to-end event timeline per run:
facts → hypotheses → attacks → resolutions → final
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from ..constants import LaneType, RoleType
from ..event_store import EventStore
from ..models import BlackboardEntry


class TimelineEvent(BaseModel):
    """
    Single event in the run timeline.
    
    Story 7.1: End-to-end event timeline.
    """
    
    timestamp: datetime = Field(
        ...,
        description="When event occurred"
    )
    
    event_type: str = Field(
        ...,
        description="Type of event (fact_added, hypothesis_created, etc.)"
    )
    
    entry_id: str = Field(
        ...,
        description="ID of the entry"
    )
    
    lane: LaneType = Field(
        ...,
        description="Blackboard lane"
    )
    
    role: RoleType = Field(
        ...,
        description="Role that created this entry"
    )
    
    version: int = Field(
        ...,
        description="Entry version"
    )
    
    summary: str = Field(
        ...,
        description="Human-readable summary"
    )
    
    details: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional event details"
    )


class RunTimeline(BaseModel):
    """
    Complete timeline for a run.
    
    Story 7.1: End-to-end event timeline per run.
    """
    
    run_id: str = Field(
        ...,
        description="Run identifier"
    )
    
    events: List[TimelineEvent] = Field(
        default_factory=list,
        description="Chronological list of events"
    )
    
    facts_count: int = Field(
        default=0,
        description="Total facts in run"
    )
    
    hypotheses_count: int = Field(
        default=0,
        description="Total hypotheses in run"
    )
    
    attacks_count: int = Field(
        default=0,
        description="Total attacks in run"
    )
    
    resolutions_count: int = Field(
        default=0,
        description="Total resolutions in run"
    )
    
    start_time: Optional[datetime] = Field(
        None,
        description="When run started"
    )
    
    end_time: Optional[datetime] = Field(
        None,
        description="When run ended"
    )
    
    duration_seconds: Optional[float] = Field(
        None,
        description="Total run duration"
    )
    
    @property
    def total_events(self) -> int:
        """Total number of events."""
        return len(self.events)
    
    def get_events_by_lane(self, lane: LaneType) -> List[TimelineEvent]:
        """Get events for a specific lane."""
        return [e for e in self.events if e.lane == lane]
    
    def get_summary(self) -> str:
        """Generate timeline summary."""
        return (
            f"Run Timeline: {self.run_id}\n"
            f"  Duration: {self.duration_seconds:.2f}s\n"
            f"  Facts: {self.facts_count}\n"
            f"  Hypotheses: {self.hypotheses_count}\n"
            f"  Attacks: {self.attacks_count}\n"
            f"  Resolutions: {self.resolutions_count}\n"
            f"  Total events: {self.total_events}"
        )


class TimelineTracer:
    """
    Generate end-to-end event timeline for runs.
    
    Story 7.1: Run Timeline Trace.
    
    Traces the complete flow:
    facts → hypotheses → attacks → resolutions → final
    
    Example:
        >>> tracer = TimelineTracer()
        >>> timeline = tracer.trace_run(run_id, event_store)
        >>> print(timeline.get_summary())
    """
    
    # Event type mappings
    EVENT_TYPES = {
        LaneType.FACTS: "fact_added",
        LaneType.HYPOTHESES: "hypothesis_created",
        LaneType.ATTACKS: "attack_made",
        LaneType.RESOLUTIONS: "resolution_reached",
        LaneType.FINAL: "decision_made",
    }
    
    def trace_run(
        self,
        run_id: str,
        event_store: EventStore,
    ) -> RunTimeline:
        """
        Generate complete timeline for a run.
        
        Args:
            run_id: Run identifier
            event_store: Event store to query
            
        Returns:
            Complete RunTimeline
        """
        events: List[TimelineEvent] = []
        counts = {lane: 0 for lane in LaneType}
        
        # Query all lanes
        run_data = event_store.query_run(run_id)
        
        # Process each lane
        for lane, entries in run_data.items():
            for entry in entries:
                event = self._entry_to_event(entry, lane)
                events.append(event)
                counts[lane] += 1
        
        # Sort by timestamp
        events.sort(key=lambda e: e.timestamp)
        
        # Calculate duration
        start_time = events[0].timestamp if events else None
        end_time = events[-1].timestamp if events else None
        duration = None
        if start_time and end_time:
            duration = (end_time - start_time).total_seconds()
        
        return RunTimeline(
            run_id=run_id,
            events=events,
            facts_count=counts.get(LaneType.FACTS, 0),
            hypotheses_count=counts.get(LaneType.HYPOTHESES, 0),
            attacks_count=counts.get(LaneType.ATTACKS, 0),
            resolutions_count=counts.get(LaneType.RESOLUTIONS, 0),
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
        )
    
    def _entry_to_event(
        self,
        entry: BlackboardEntry,
        lane: LaneType,
    ) -> TimelineEvent:
        """Convert a blackboard entry to a timeline event."""
        envelope = entry.envelope
        payload = entry.payload
        
        # Get event type
        event_type = self.EVENT_TYPES.get(lane, "unknown")
        
        # Build summary based on lane
        summary = self._build_summary(lane, payload)
        
        # Extract details
        details = self._extract_details(lane, payload)
        
        return TimelineEvent(
            timestamp=envelope.timestamp,
            event_type=event_type,
            entry_id=envelope.entry_id,
            lane=lane,
            role=envelope.role,
            version=envelope.version,
            summary=summary,
            details=details,
        )
    
    def _build_summary(self, lane: LaneType, payload: Any) -> str:
        """Build human-readable summary for an event."""
        if lane == LaneType.FACTS:
            return f"Fact: {payload.key} = {payload.value}"
        elif lane == LaneType.HYPOTHESES:
            claim = payload.claim[:50] + "..." if len(payload.claim) > 50 else payload.claim
            return f"Hypothesis: {claim}"
        elif lane == LaneType.ATTACKS:
            return f"Attack on {payload.target_hypothesis_id}: {payload.contradiction_type}"
        elif lane == LaneType.RESOLUTIONS:
            return f"Resolved {len(payload.resolved_items)} items"
        elif lane == LaneType.FINAL:
            return f"Final score: {payload.score}"
        return "Unknown event"
    
    def _extract_details(self, lane: LaneType, payload: Any) -> Dict[str, Any]:
        """Extract relevant details from payload."""
        if lane == LaneType.FACTS:
            return {
                "fact_id": payload.fact_id,
                "key": payload.key,
                "value": payload.value,
                "source": payload.source_engine,
            }
        elif lane == LaneType.HYPOTHESES:
            return {
                "hypothesis_id": payload.hypothesis_id,
                "agent_id": payload.agent_id,
                "confidence": payload.confidence,
            }
        elif lane == LaneType.ATTACKS:
            return {
                "attack_id": payload.attack_id,
                "target": payload.target_hypothesis_id,
                "severity": payload.severity,
            }
        elif lane == LaneType.RESOLUTIONS:
            return {
                "resolution_id": payload.resolution_id,
                "resolved": payload.resolved_items,
                "unresolved": payload.unresolved_items,
            }
        elif lane == LaneType.FINAL:
            return {
                "score": payload.score,
                "confidence": payload.confidence,
                "state": payload.state.value,
            }
        return {}
    
    def export_timeline(
        self,
        timeline: RunTimeline,
        format: str = "text",
    ) -> str:
        """
        Export timeline in specified format.
        
        Args:
            timeline: RunTimeline to export
            format: "text", "json", or "markdown"
            
        Returns:
            Formatted string
        """
        if format == "json":
            return timeline.model_dump_json(indent=2)
        elif format == "markdown":
            return self._export_markdown(timeline)
        else:
            return self._export_text(timeline)
    
    def _export_text(self, timeline: RunTimeline) -> str:
        """Export as plain text."""
        lines = [
            f"=== Run Timeline: {timeline.run_id} ===",
            f"Duration: {timeline.duration_seconds or 0:.2f}s",
            "",
        ]
        
        for event in timeline.events:
            ts = event.timestamp.strftime("%H:%M:%S.%f")[:-3]
            lines.append(f"[{ts}] {event.event_type}: {event.summary}")
        
        lines.append("")
        lines.append(f"Total: {timeline.total_events} events")
        
        return "\n".join(lines)
    
    def _export_markdown(self, timeline: RunTimeline) -> str:
        """Export as markdown."""
        lines = [
            f"# Run Timeline: {timeline.run_id}",
            "",
            f"**Duration**: {timeline.duration_seconds or 0:.2f}s",
            "",
            "| Time | Event | Summary |",
            "|------|-------|---------|",
        ]
        
        for event in timeline.events:
            ts = event.timestamp.strftime("%H:%M:%S")
            lines.append(f"| {ts} | {event.event_type} | {event.summary} |")
        
        return "\n".join(lines)
