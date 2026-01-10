"""
Deterministic Engine Demo - BBOX Facts Loader

This script demonstrates loading facts from the BBOX analysis into the
blackboard system using the deterministic engine role.

Story 1.2: Event Store + Versioning + Provenance
Story 1.3: Write ACL Enforcement  
"""

import math
from datetime import datetime, timezone
from typing import Dict, List, Tuple

from src.blackboard import (
    # Models
    BlackboardEnvelope,
    DataQuality,
    FactPayload,
    FactEntry,
    # Enums
    LaneType,
    RoleType,
    # Event Store
    InMemoryEventStore,
)


# =============================================================================
# BBOX FACTS DATA (FY2025)
# =============================================================================

BBOX_FACTS_2025 = {
    # Key debt metrics
    "total_debt": 942.0,
    "interest_coverage": 3.710345,
    "st_debt_share": 0.022293,
    "wacd": 0.0,
    "ocf_to_debt": -0.088110,
    "ebitda_cagr": 9.07,
    "finance_cost_cagr": 10.29,
    "debt_cagr": 30.18,
    "quick_ratio": 0.722892,
    "cash_ratio": 0.275904,
    "ocf_to_cl": -0.1,
    "interest_coverage_ocf": 0.572414,
    "cash_coverage_st_debt": 10.904762,
    # Balance sheet
    "net_debt": 713.0,
    "cash": 229.0,
    "equity": 759.0,
    "ebit": 538.0,
    "ebitda": 651.0,
    "interest_cost": 145.0,
    "ffo": 499.64,
    "de_ratio": 27.705882,
    "debt_ebitda": 1.447005,
    "net_debt_ebitda": 1.095238,
    "ffo_coverage": 3.445793,
    "short_term_debt": 21.0,
    "long_term_debt": 633.0,
    # Income statement
    "revenue": 5967.0,
    "net_income": 205.0,
    "operating_cash_flow": -83.0,
    "current_liabilities": 830.0,
    "current_ratio": 0.98,
    # Efficiency
    "dso": 34.683258,
    "dio": 27.810459,
    "dpo": 73.631501,
    "nwc": 221.0,
    "asset_turnover": 7.759428,
    # Quality
    "qoe": -0.429268,
    "accruals_ratio": 0.095378,
    "revenue_quality": -0.014748,
}


def run_deterministic_engine(
    company: str,
    period: str,
    facts_data: Dict[str, float],
    store: InMemoryEventStore,
) -> Tuple[str, List[FactEntry]]:
    """
    Run deterministic engine to load facts into blackboard.
    
    This simulates what a real deterministic financial engine would do:
    1. Calculate financial metrics from raw data
    2. Create FactEntry objects with provenance
    3. Store facts in the blackboard (Facts lane only)
    
    Args:
        company: Company identifier
        period: Fiscal period (e.g., "FY2025")
        facts_data: Dictionary of metric_key -> value
        store: Blackboard event store
        
    Returns:
        Tuple of (run_id, list of created facts)
    """
    run_id = f"{company}_{period}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    created_facts = []
    
    print(f"\n🔧 Deterministic Engine: Starting run {run_id}")
    print(f"   Company: {company}")
    print(f"   Period: {period}")
    print(f"   Facts to store: {len(facts_data)}")
    
    for idx, (key, value) in enumerate(facts_data.items(), start=1):
        # Skip NaN values
        if isinstance(value, float) and math.isnan(value):
            print(f"   ⚠️  Skipping {key}: NaN value")
            continue
        
        fact_id = f"fact_{company}_{period}_{key}"
        
        # Create fact entry with full provenance
        fact = FactEntry(
            envelope=BlackboardEnvelope(
                run_id=run_id,
                entry_id=f"entry_{idx:04d}",
                lane=LaneType.FACTS,
                version=1,
                timestamp=datetime.now(timezone.utc),
                created_by="deterministic_engine_v1",
                role=RoleType.DETERMINISTIC_ENGINE,
            ),
            payload=FactPayload(
                fact_id=fact_id,
                key=key,
                value=value,
                unit="ratio" if "ratio" in key or "pct" in key else "amount",
                period=period,
                source_engine="deterministic_engine_v1",
                data_quality=DataQuality(
                    quality_score=0.95,  # High confidence from deterministic source
                    is_stale=False,
                    staleness_flags=[],
                    anomaly_detected=False,
                ),
            ),
        )
        
        # Store in blackboard
        store.append(fact)
        created_facts.append(fact)
    
    print(f"   ✅ Stored {len(created_facts)} facts in blackboard")
    return run_id, created_facts


def verify_storage(
    run_id: str,
    store: InMemoryEventStore,
) -> bool:
    """
    Verify facts are stored correctly in blackboard.
    
    Checks:
    1. Facts are retrievable by run_id
    2. All facts are in FACTS lane
    3. Versioning is correct
    4. Provenance is preserved
    """
    print(f"\n🔍 Verifying storage for run {run_id}")
    
    # Query facts from store
    facts = store.query_lane(run_id, LaneType.FACTS)
    
    if not facts:
        print("   ❌ No facts found!")
        return False
    
    print(f"   ✅ Found {len(facts)} facts in blackboard")
    
    # Verify each fact
    errors = []
    for fact in facts:
        if not isinstance(fact, FactEntry):
            errors.append(f"   ❌ Entry {fact.envelope.entry_id} is not FactEntry")
            continue
        
        # Check lane
        if fact.envelope.lane != LaneType.FACTS:
            errors.append(f"   ❌ {fact.payload.fact_id}: wrong lane {fact.envelope.lane}")
        
        # Check role
        if fact.envelope.role != RoleType.DETERMINISTIC_ENGINE:
            errors.append(f"   ❌ {fact.payload.fact_id}: wrong role {fact.envelope.role}")
        
        # Check version
        if fact.envelope.version != 1:
            errors.append(f"   ❌ {fact.payload.fact_id}: unexpected version {fact.envelope.version}")
    
    if errors:
        for err in errors:
            print(err)
        return False
    
    print("   ✅ All facts have correct provenance")
    print("   ✅ All facts are in FACTS lane")
    print("   ✅ All facts have version 1")
    
    # Show sample facts
    print("\n   📊 Sample Facts:")
    for fact in facts[:5]:
        print(f"      - {fact.payload.key}: {fact.payload.value}")
    
    return True


def run_replay_and_audit(run_id: str, store: InMemoryEventStore) -> bool:
    """
    Run replay harness and audit checklist on stored facts.
    """
    print(f"\n🔄 Running Replay Harness for {run_id}")
    
    # Replay timeline
    timeline = store.replay_timeline(run_id)
    print(f"   Timeline events: {timeline.total_events}")
    print(f"   Lanes present: {[l.value for l in timeline.lanes_present]}")
    print(f"   Duration: {timeline.duration_seconds:.3f}s")
    
    # Run audit
    audit = store.run_audit_checklist(run_id)
    print(f"\n🔍 Audit Checklist:")
    print(f"   Checks run: {audit.checks_run}")
    print(f"   Checks passed: {audit.checks_passed}")
    print(f"   All passed: {audit.all_checks_passed}")
    
    if audit.issues:
        print("   Issues:")
        for issue in audit.issues:
            print(f"      ❌ {issue}")
    
    return audit.all_checks_passed


def main():
    """Run the deterministic engine demo."""
    print("=" * 60)
    print("DETERMINISTIC ENGINE - BBOX Facts Loader")
    print("=" * 60)
    
    # Create blackboard store
    store = InMemoryEventStore(enforce_acl=True)
    
    # Run deterministic engine
    run_id, facts = run_deterministic_engine(
        company="BBOX",
        period="FY2025",
        facts_data=BBOX_FACTS_2025,
        store=store,
    )
    
    # Verify storage
    storage_ok = verify_storage(run_id, store)
    
    # Run replay and audit
    audit_ok = run_replay_and_audit(run_id, store)
    
    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"   Run ID: {run_id}")
    print(f"   Facts stored: {len(facts)}")
    print(f"   Storage verified: {'✅' if storage_ok else '❌'}")
    print(f"   Audit passed: {'✅' if audit_ok else '❌'}")
    
    # Get store stats
    stats = store.get_stats()
    print(f"\n   📈 Store Stats:")
    print(f"      Total runs: {stats['total_runs']}")
    print(f"      Total entries: {stats['total_entries']}")
    print(f"      Total versions: {stats['total_versions']}")
    
    return store, run_id


if __name__ == "__main__":
    store, run_id = main()
