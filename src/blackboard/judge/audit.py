"""
Audit Bundle Generator (judge.v1)

EPIC 6: Executive Summary Judge
Story 6.3: Audit Bundle Generator

This module produces evidence map + blackboard timeline + rule triggers
as a retrievable bundle.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from ..event_store import EventStore
from ..models import (
    FactEntry,
    HypothesisEntry,
    AttackEntry,
    ResolutionEntry,
)
from ..correlation.models import OverrideTrace

from .models import (
    AuditBundle,
    EvidenceMapping,
    AuditTimelineEvent,
    TimelineEventType,
)


class AuditBundleGenerator:
    """
    Generate full audit bundle.
    
    Story 6.3: Produce evidence map + blackboard timeline + rule triggers.
    
    The audit bundle provides complete traceability for any run:
    - Evidence map linking claims to supporting evidence
    - Chronological timeline of all blackboard events
    - All correlation rule triggers
    
    Example:
        >>> generator = AuditBundleGenerator()
        >>> bundle = generator.generate(run_id, event_store, overrides)
    """
    
    def generate(
        self,
        run_id: str,
        facts: List[FactEntry] = None,
        hypotheses: List[HypothesisEntry] = None,
        attacks: List[AttackEntry] = None,
        resolutions: List[ResolutionEntry] = None,
        overrides: List[OverrideTrace] = None,
    ) -> AuditBundle:
        """
        Generate complete audit bundle.
        
        Args:
            run_id: Run identifier
            facts: Fact entries
            hypotheses: Hypothesis entries
            attacks: Attack entries
            resolutions: Resolution entries
            overrides: Override traces from correlation engine
            
        Returns:
            Complete AuditBundle
        """
        facts = facts or []
        hypotheses = hypotheses or []
        attacks = attacks or []
        resolutions = resolutions or []
        overrides = overrides or []
        
        # Build evidence map
        evidence_map = self.build_evidence_map(hypotheses, facts)
        
        # Build timeline
        timeline = self.build_timeline(
            facts, hypotheses, attacks, resolutions, overrides
        )
        
        # Format rule triggers
        rule_triggers = self.format_rule_triggers(overrides)
        
        return AuditBundle(
            run_id=run_id,
            evidence_map=evidence_map,
            timeline=timeline,
            rule_triggers=rule_triggers,
            facts_count=len(facts),
            hypotheses_count=len(hypotheses),
            attacks_count=len(attacks),
            resolutions_count=len(resolutions),
        )
    
    def build_evidence_map(
        self,
        hypotheses: List[HypothesisEntry],
        facts: List[FactEntry],
    ) -> List[EvidenceMapping]:
        """
        Build mapping of claims to evidence.
        
        Story 6.3: Evidence map.
        
        Args:
            hypotheses: Hypothesis entries
            facts: Fact entries for lookup
            
        Returns:
            List of EvidenceMapping
        """
        mappings = []
        
        # Create fact lookup
        fact_lookup = {f.payload.fact_id: f for f in facts}
        
        for hyp in hypotheses:
            payload = hyp.payload
            
            mapping = EvidenceMapping(
                claim_id=payload.hypothesis_id,
                claim_text=payload.claim,
                evidence_refs=payload.evidence_refs,
                fact_ids=payload.linked_facts,
                confidence=payload.confidence,
            )
            mappings.append(mapping)
        
        return mappings
    
    def build_timeline(
        self,
        facts: List[FactEntry],
        hypotheses: List[HypothesisEntry],
        attacks: List[AttackEntry],
        resolutions: List[ResolutionEntry],
        overrides: List[OverrideTrace],
    ) -> List[AuditTimelineEvent]:
        """
        Build chronological event timeline.
        
        Story 6.3: Blackboard timeline.
        
        Args:
            facts: Fact entries
            hypotheses: Hypothesis entries
            attacks: Attack entries
            resolutions: Resolution entries
            overrides: Override traces
            
        Returns:
            Sorted list of AuditTimelineEvent
        """
        events = []
        
        # Add fact events
        for fact in facts:
            events.append(AuditTimelineEvent(
                event_type=TimelineEventType.FACT_ADDED,
                timestamp=fact.envelope.timestamp,
                entry_id=fact.payload.fact_id,
                summary=f"Fact added: {fact.payload.key}",
                details={
                    "key": fact.payload.key,
                    "value": fact.payload.value,
                    "source": fact.payload.source_engine,
                },
            ))
        
        # Add hypothesis events
        for hyp in hypotheses:
            events.append(AuditTimelineEvent(
                event_type=TimelineEventType.HYPOTHESIS_CREATED,
                timestamp=hyp.envelope.timestamp,
                entry_id=hyp.payload.hypothesis_id,
                summary=f"Hypothesis: {hyp.payload.claim[:50]}...",
                details={
                    "agent_id": hyp.payload.agent_id,
                    "confidence": hyp.payload.confidence,
                    "linked_facts": hyp.payload.linked_facts,
                },
            ))
        
        # Add attack events
        for attack in attacks:
            events.append(AuditTimelineEvent(
                event_type=TimelineEventType.ATTACK_MADE,
                timestamp=attack.envelope.timestamp,
                entry_id=attack.payload.attack_id,
                summary=f"Attack on {attack.payload.target_hypothesis_id}",
                details={
                    "critic_id": attack.payload.critic_id,
                    "severity": attack.payload.severity,
                    "type": attack.payload.contradiction_type,
                },
            ))
        
        # Add resolution events
        for res in resolutions:
            events.append(AuditTimelineEvent(
                event_type=TimelineEventType.RESOLUTION_REACHED,
                timestamp=res.envelope.timestamp,
                entry_id=res.payload.resolution_id,
                summary=f"Resolved {len(res.payload.resolved_items)} item(s)",
                details={
                    "resolved": res.payload.resolved_items,
                    "unresolved": res.payload.unresolved_items,
                    "convergence": res.payload.convergence_score,
                },
            ))
        
        # Add override events
        for override in overrides:
            events.append(AuditTimelineEvent(
                event_type=TimelineEventType.OVERRIDE_APPLIED,
                timestamp=override.timestamp,
                entry_id=override.rule_id,
                summary=f"Override: {override.rule_name}",
                details={
                    "action": override.action.value,
                    "impact": override.impact,
                    "score_before": override.score_before,
                    "score_after": override.score_after,
                },
            ))
        
        # Sort by timestamp
        events.sort(key=lambda e: e.timestamp)
        
        return events
    
    def format_rule_triggers(
        self,
        overrides: List[OverrideTrace],
    ) -> List[Dict[str, Any]]:
        """
        Format rule triggers for bundle.
        
        Story 6.3: Rule triggers.
        
        Args:
            overrides: Override traces from correlation engine
            
        Returns:
            List of trigger dictionaries
        """
        triggers = []
        
        for override in overrides:
            triggers.append({
                "rule_id": override.rule_id,
                "rule_name": override.rule_name,
                "severity": override.severity.value,
                "action": override.action.value,
                "triggering_facts": override.triggering_facts,
                "thresholds": override.thresholds,
                "impact": override.impact,
                "score_before": override.score_before,
                "score_after": override.score_after,
            })
        
        return triggers
    
    def generate_from_event_store(
        self,
        run_id: str,
        event_store: EventStore,
        overrides: List[OverrideTrace] = None,
    ) -> AuditBundle:
        """
        Generate bundle by querying event store.
        
        Args:
            run_id: Run identifier
            event_store: Event store to query
            overrides: Override traces
            
        Returns:
            Complete AuditBundle
        """
        from ..constants import LaneType
        
        # Query all entries for run
        facts = event_store.query_lane(run_id, LaneType.FACTS)
        hypotheses = event_store.query_lane(run_id, LaneType.HYPOTHESES)
        attacks = event_store.query_lane(run_id, LaneType.ATTACKS)
        resolutions = event_store.query_lane(run_id, LaneType.RESOLUTIONS)
        
        return self.generate(
            run_id=run_id,
            facts=facts,
            hypotheses=hypotheses,
            attacks=attacks,
            resolutions=resolutions,
            overrides=overrides or [],
        )
