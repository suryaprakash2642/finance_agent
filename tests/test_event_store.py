"""
Event Store Tests for Story 1.2

Tests append-only semantics, versioning, and provenance tracking.
"""

import sys
from pathlib import Path
from datetime import datetime, timezone

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pytest
from src.blackboard import (
    InMemoryEventStore,
    EventStore,
    FactEntry,
    HypothesisEntry,
    BlackboardEnvelope,
    FactPayload,
    HypothesisPayload,
    DataQuality,
    LaneType,
    RoleType,
    HypothesisStatus,
    VersioningError,
    ACLViolation,
)


def create_fact_entry(
    run_id: str = "run_001",
    entry_id: str = "fact_001",
    version: int = 1,
    value: float = 100.0,
) -> FactEntry:
    """Helper to create test fact entries"""
    envelope = BlackboardEnvelope(
        run_id=run_id,
        entry_id=entry_id,
        lane=LaneType.FACTS,
        version=version,
        timestamp=datetime.now(timezone.utc),  # Timezone-aware
        created_by="test_engine",
        role=RoleType.DETERMINISTIC_ENGINE,
    )
    
    payload = FactPayload(
        fact_id=entry_id,
        key="test_metric",
        value=value,
        unit="USD",
        period="FY2023",
        source_engine="test_engine",
        data_quality=DataQuality(
            quality_score=0.95,
            is_stale=False,
            staleness_flags=[],
            anomaly_detected=False,
        ),
    )
    
    return FactEntry(envelope=envelope, payload=payload)


def create_hypothesis_entry(
    run_id: str = "run_001",
    entry_id: str = "hyp_001",
    version: int = 1,
    claim: str = "Test claim",
) -> HypothesisEntry:
    """Helper to create test hypothesis entries"""
    envelope = BlackboardEnvelope(
        run_id=run_id,
        entry_id=entry_id,
        lane=LaneType.HYPOTHESES,
        version=version,
        timestamp=datetime.now(timezone.utc),  # Timezone-aware
        created_by="analyst_001",
        role=RoleType.ANALYST_AGENT,
    )
    
    payload = HypothesisPayload(
        hypothesis_id=entry_id,
        agent_id="analyst_001",
        claim=claim,
        linked_facts=["fact_001"],
        confidence=0.75,
        evidence_refs=["doc_001"],
        ttl_rounds=3,
        status=HypothesisStatus.ACTIVE,
    )
    
    return HypothesisEntry(envelope=envelope, payload=payload)


class TestAppendOnlySemantics:
    """Test that event store is truly append-only"""
    
    def test_can_append_entry(self):
        """Test basic append operation"""
        store = InMemoryEventStore()
        entry = create_fact_entry(version=1)
        
        # Should not raise
        store.append(entry)
        
        # Verify it was stored
        retrieved = store.get_latest("run_001", "fact_001")
        assert retrieved is not None
        assert retrieved.envelope.entry_id == "fact_001"
    
    def test_cannot_append_same_version_twice(self):
        """Test that same version cannot be appended twice"""
        store = InMemoryEventStore()
        entry_v1 = create_fact_entry(version=1)
        
        # First append succeeds
        store.append(entry_v1)
        
        # Second append of same version fails
        with pytest.raises(VersioningError) as exc_info:
            store.append(entry_v1)
        
        # Error message should indicate version sequence problem
        assert "expected version 2, got 1" in str(exc_info.value)
    
    def test_cannot_skip_versions(self):
        """Test that versions must be sequential"""
        store = InMemoryEventStore()
        entry_v1 = create_fact_entry(version=1)
        entry_v3 = create_fact_entry(version=3)  # Skip v2!
        
        store.append(entry_v1)
        
        with pytest.raises(VersioningError) as exc_info:
            store.append(entry_v3)
        
        assert "expected version 2" in str(exc_info.value)


class TestVersioning:
    """Test versioning behavior"""
    
    def test_first_version_must_be_one(self):
        """Test that first version must be 1"""
        store = InMemoryEventStore()
        entry_v2 = create_fact_entry(version=2)  # Start with v2
        
        with pytest.raises(VersioningError) as exc_info:
            store.append(entry_v2)
        
        assert "expected version 1" in str(exc_info.value)
    
    def test_versions_increment_sequentially(self):
        """Test that versions increment 1, 2, 3, ..."""
        store = InMemoryEventStore()
        
        # Append versions 1, 2, 3
        for v in [1, 2, 3]:
            entry = create_fact_entry(version=v, value=v * 100.0)
            store.append(entry)
        
        # Verify all versions exist
        v1 = store.get_version("run_001", "fact_001", 1)
        v2 = store.get_version("run_001", "fact_001", 2)
        v3 = store.get_version("run_001", "fact_001", 3)
        
        assert v1.payload.value == 100.0
        assert v2.payload.value == 200.0
        assert v3.payload.value == 300.0
    
    def test_get_latest_returns_highest_version(self):
        """Test that get_latest returns the most recent version"""
        store = InMemoryEventStore()
        
        # Append 3 versions
        for v in [1, 2, 3]:
            entry = create_fact_entry(version=v, value=v * 100.0)
            store.append(entry)
        
        latest = store.get_latest("run_001", "fact_001")
        
        assert latest is not None
        assert latest.envelope.version == 3
        assert latest.payload.value == 300.0
    
    def test_all_versions_preserved(self):
        """Test that all versions are preserved in history"""
        store = InMemoryEventStore()
        
        # Create 5 versions
        for v in range(1, 6):
            entry = create_fact_entry(version=v, value=v * 10.0)
            store.append(entry)
        
        history = store.get_history("run_001", "fact_001")
        
        assert len(history) == 5
        assert [e.envelope.version for e in history] == [1, 2, 3, 4, 5]
        assert [e.payload.value for e in history] == [10.0, 20.0, 30.0, 40.0, 50.0]


class TestProvenance:
    """Test provenance tracking"""
    
    def test_provenance_always_present(self):
        """Test that all entries have complete provenance"""
        store = InMemoryEventStore()
        entry = create_fact_entry(version=1)
        
        store.append(entry)
        retrieved = store.get_latest("run_001", "fact_001")
        
        # Validate provenance fields
        assert retrieved.envelope.timestamp is not None
        assert isinstance(retrieved.envelope.timestamp, datetime)
        assert retrieved.envelope.created_by == "test_engine"
        assert retrieved.envelope.role == RoleType.DETERMINISTIC_ENGINE
        assert retrieved.envelope.run_id == "run_001"
        assert retrieved.envelope.entry_id == "fact_001"
    
    def test_provenance_preserved_across_versions(self):
        """Test that each version has its own provenance"""
        store = InMemoryEventStore()
        
        # V1 created at time T1
        import time
        entry_v1 = create_fact_entry(version=1)
        store.append(entry_v1)
        
        # Small delay to ensure different timestamp
        time.sleep(0.01)
        
        # V2 created at time T2
        entry_v2 = create_fact_entry(version=2, value=200.0)
        store.append(entry_v2)
        
        # Both versions have provenance
        v1 = store.get_version("run_001", "fact_001", 1)
        v2 = store.get_version("run_001", "fact_001", 2)
        
        assert v1.envelope.timestamp is not None
        assert v2.envelope.timestamp is not None
        # V2 timestamp should be >= V1 timestamp
        assert v2.envelope.timestamp >= v1.envelope.timestamp


class TestACLIntegration:
    """Test integration with ACL enforcement"""
    
    def test_acl_enforced_by_default(self):
        """Test that ACL is enforced by default"""
        store = InMemoryEventStore(enforce_acl=True)
        
        # Try to write facts with wrong role
        envelope = BlackboardEnvelope(
            run_id="run_001",
            entry_id="fact_001",
            lane=LaneType.FACTS,
            version=1,
            timestamp=datetime.now(timezone.utc),  # Timezone-aware
            created_by="analyst_001",
            role=RoleType.ANALYST_AGENT,  # Wrong role!
        )
        
        payload = FactPayload(
            fact_id="fact_001",
            key="test",
            value=100,
            unit="USD",
            period="FY2023",
            source_engine="test",
            data_quality=DataQuality(
                quality_score=1.0,
                is_stale=False,
                staleness_flags=[],
                anomaly_detected=False,
            ),
        )
        
        entry = FactEntry(envelope=envelope, payload=payload)
        
        with pytest.raises(ACLViolation):
            store.append(entry)
    
    def test_acl_can_be_disabled(self):
        """Test that ACL enforcement can be disabled for testing"""
        store = InMemoryEventStore(enforce_acl=False)
        
        # Same wrong-role entry as above
        envelope = BlackboardEnvelope(
            run_id="run_001",
            entry_id="fact_001",
            lane=LaneType.FACTS,
            version=1,
            timestamp=datetime.now(timezone.utc),  # Timezone-aware
            created_by="analyst_001",
            role=RoleType.ANALYST_AGENT,  # Wrong role, but ACL disabled
        )
        
        payload = FactPayload(
            fact_id="fact_001",
            key="test",
            value=100,
            unit="USD",
            period="FY2023",
            source_engine="test",
            data_quality=DataQuality(
                quality_score=1.0,
                is_stale=False,
                staleness_flags=[],
                anomaly_detected=False,
            ),
        )
        
        entry = FactEntry(envelope=envelope, payload=payload)
        
        # Should not raise when ACL is disabled
        store.append(entry)


class TestQueryOperations:
    """Test query and retrieval operations"""
    
    def test_query_lane_returns_latest_versions(self):
        """Test querying all entries in a lane"""
        store = InMemoryEventStore()
        
        # Add multiple facts with versions
        for i in range(3):
            entry_id = f"fact_{i:03d}"
            # Add 2 versions each
            for v in [1, 2]:
                entry = create_fact_entry(
                    entry_id=entry_id,
                    version=v,
                    value=(i + 1) * v * 100.0
                )
                store.append(entry)
        
        facts = store.query_lane("run_001", LaneType.FACTS)
        
        # Should get 3 entries (latest versions only)
        assert len(facts) == 3
        # All should be version 2
        assert all(e.envelope.version == 2 for e in facts)
    
    def test_query_run_groups_by_lane(self):
        """Test querying all entries for a run"""
        store = InMemoryEventStore()
        
        # Add 2 facts
        for i in range(2):
            entry = create_fact_entry(entry_id=f"fact_{i:03d}")
            store.append(entry)
        
        # Add 2 hypotheses
        for i in range(2):
            entry = create_hypothesis_entry(entry_id=f"hyp_{i:03d}")
            store.append(entry)
        
        result = store.query_run("run_001")
        
        assert LaneType.FACTS in result
        assert LaneType.HYPOTHESES in result
        assert len(result[LaneType.FACTS]) == 2
        assert len(result[LaneType.HYPOTHESES]) == 2
    
    def test_get_version_returns_none_if_not_found(self):
        """Test that get_version returns None for non-existent versions"""
        store = InMemoryEventStore()
        entry = create_fact_entry(version=1)
        store.append(entry)
        
        # Version 2 doesn't exist
        result = store.get_version("run_001", "fact_001", 2)
        assert result is None
    
    def test_get_latest_returns_none_if_not_found(self):
        """Test that get_latest returns None for non-existent entries"""
        store = InMemoryEventStore()
        
        result = store.get_latest("run_999", "nonexistent")
        assert result is None


class TestMultipleRuns:
    """Test isolation between runs"""
    
    def test_entries_isolated_by_run_id(self):
        """Test that entries are properly isolated by run_id"""
        store = InMemoryEventStore()
        
        # Add fact to run_001
        entry_run1 = create_fact_entry(run_id="run_001", entry_id="fact_001")
        store.append(entry_run1)
        
        # Add fact to run_002 with same entry_id
        entry_run2 = create_fact_entry(run_id="run_002", entry_id="fact_001")
        store.append(entry_run2)
        
        # Both should exist independently
        from_run1 = store.get_latest("run_001", "fact_001")
        from_run2 = store.get_latest("run_002", "fact_001")
        
        assert from_run1 is not None
        assert from_run2 is not None
        assert from_run1.envelope.run_id == "run_001"
        assert from_run2.envelope.run_id == "run_002"


class TestStatistics:
    """Test event store statistics"""
    
    def test_get_stats(self):
        """Test statistics gathering"""
        store = InMemoryEventStore()
        
        # Add entries to 2 runs
        for run_id in ["run_001", "run_002"]:
            # 2 facts each with 3 versions
            for i in range(2):
                entry_id = f"fact_{i:03d}"
                for v in [1, 2, 3]:
                    entry = create_fact_entry(
                        run_id=run_id,
                        entry_id=entry_id,
                        version=v
                    )
                    store.append(entry)
        
        stats = store.get_stats()
        
        assert stats["total_runs"] == 2
        assert stats["total_entries"] == 4  # 2 per run
        assert stats["total_versions"] == 12  # 2 runs × 2 entries × 3 versions


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
