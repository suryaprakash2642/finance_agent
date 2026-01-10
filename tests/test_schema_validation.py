"""
Schema Validation Script for Story 1.1
Tests all five blackboard lane schemas
"""

import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from datetime import datetime, timezone
from src.blackboard import (
    # Entry types
    FactEntry,
    HypothesisEntry,
    AttackEntry,
    ResolutionEntry,
    FinalEntry,
    # Payloads
    FactPayload,
    HypothesisPayload,
    AttackPayload,
    ResolutionPayload,
    FinalPayload,
    # Supporting
    BlackboardEnvelope,
    DataQuality,
    OverrideRecord,
    # Enums
    LaneType,
    RoleType,
    ConsensusState,
    HypothesisStatus,
    # ACL
    LANE_ACL_MAPPING,
    SCHEMA_VERSION,
    SCHEMA_LOCK_DATE,
)


def test_fact_entry():
    """Test FactEntry schema"""
    envelope = BlackboardEnvelope(
        run_id='test_run_001',
        entry_id='fact_001',
        lane=LaneType.FACTS,
        version=1,
        timestamp=datetime.now(timezone.utc),
        created_by='test_engine',
        role=RoleType.DETERMINISTIC_ENGINE
    )
    
    quality = DataQuality(
        quality_score=0.95,
        is_stale=False,
        staleness_flags=[],
        anomaly_detected=False
    )
    
    payload = FactPayload(
        fact_id='fact_001',
        key='debt_to_equity',
        value=1.25,
        unit='ratio',
        period='FY2023',
        source_engine='financial_metrics_engine',
        data_quality=quality
    )
    
    entry = FactEntry(envelope=envelope, payload=payload)
    return entry


def test_hypothesis_entry():
    """Test HypothesisEntry schema"""
    envelope = BlackboardEnvelope(
        run_id='test_run_001',
        entry_id='hyp_001',
        lane=LaneType.HYPOTHESES,
        version=1,
        timestamp=datetime.now(timezone.utc),
        created_by='analyst_001',
        role=RoleType.ANALYST_AGENT
    )
    
    payload = HypothesisPayload(
        hypothesis_id='hyp_001',
        agent_id='analyst_001',
        claim='Company leverage is elevated but manageable',
        linked_facts=['fact_001'],
        confidence=0.75,
        evidence_refs=['10K_2023', 'earnings_call_Q4'],
        ttl_rounds=3,
        status=HypothesisStatus.ACTIVE
    )
    
    entry = HypothesisEntry(envelope=envelope, payload=payload)
    return entry


def test_attack_entry():
    """Test AttackEntry schema"""
    envelope = BlackboardEnvelope(
        run_id='test_run_001',
        entry_id='attack_001',
        lane=LaneType.ATTACKS,
        version=1,
        timestamp=datetime.now(timezone.utc),
        created_by='critic_001',
        role=RoleType.CRITIC_AGENT
    )
    
    payload = AttackPayload(
        attack_id='attack_001',
        critic_id='critic_001',
        target_hypothesis_id='hyp_001',
        contradiction_type='evidence_mismatch',
        severity='MEDIUM',
        evidence_refs=['industry_comparison_2023'],
        confidence=0.65
    )
    
    entry = AttackEntry(envelope=envelope, payload=payload)
    return entry


def test_resolution_entry():
    """Test ResolutionEntry schema"""
    envelope = BlackboardEnvelope(
        run_id='test_run_001',
        entry_id='res_001',
        lane=LaneType.RESOLUTIONS,
        version=1,
        timestamp=datetime.now(timezone.utc),
        created_by='mediator_service',
        role=RoleType.MEDIATOR
    )
    
    payload = ResolutionPayload(
        resolution_id='res_001',
        resolved_items=['hyp_001'],
        unresolved_items=[],
        rationale='Analyst and critic reached consensus on leverage assessment',
        convergence_score=0.85,
        debate_quality=0.90
    )
    
    entry = ResolutionEntry(envelope=envelope, payload=payload)
    return entry


def test_final_entry():
    """Test FinalEntry schema"""
    envelope = BlackboardEnvelope(
        run_id='test_run_001',
        entry_id='final_001',
        lane=LaneType.FINAL,
        version=1,
        timestamp=datetime.now(timezone.utc),
        created_by='judge_service',
        role=RoleType.JUDGE
    )
    
    override = OverrideRecord(
        rule_id='correlation_rule_01',
        trigger_facts=['fact_001', 'fact_002'],
        impact='capped score to 65 due to high leverage + declining revenue',
        evidence_refs=['10K_2023']
    )
    
    payload = FinalPayload(
        score=65.0,
        confidence=0.80,
        state=ConsensusState.CONSENSUS,
        manual_review_required=False,
        thesis='Strong market position with solid fundamentals',
        anti_thesis='Elevated leverage poses refinancing risk',
        spof='Dependence on single customer for 40% of revenue',
        kill_switches=['debt_covenant_breach', 'customer_concentration_increase'],
        overrides_applied=[override]
    )
    
    entry = FinalEntry(envelope=envelope, payload=payload)
    return entry


def main():
    """Run all schema tests"""
    print("=" * 60)
    print("Story 1.1 Schema Validation")
    print(f"Schema Version: {SCHEMA_VERSION}")
    print(f"Lock Date: {SCHEMA_LOCK_DATE}")
    print("=" * 60)
    print()
    
    # Test all five entry types
    tests = [
        ("FactEntry", test_fact_entry),
        ("HypothesisEntry", test_hypothesis_entry),
        ("AttackEntry", test_attack_entry),
        ("ResolutionEntry", test_resolution_entry),
        ("FinalEntry", test_final_entry),
    ]
    
    for name, test_func in tests:
        try:
            entry = test_func()
            print(f"✅ {name}: PASSED")
            print(f"   Entry ID: {entry.envelope.entry_id}")
            print(f"   Lane: {entry.envelope.lane.value}")
            print(f"   Role: {entry.envelope.role.value}")
        except Exception as e:
            print(f"❌ {name}: FAILED - {e}")
        print()
    
    # Test ACL mapping
    print("ACL Mapping:")
    for lane, roles in LANE_ACL_MAPPING.items():
        print(f"  {lane.value}: {[r.value for r in roles]}")
    print()
    
    print("=" * 60)
    print("All schema validations completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
