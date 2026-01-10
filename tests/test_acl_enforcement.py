"""
ACL Enforcement Tests for Story 1.1/1.3

Tests the enforce_write_acl function and ACLViolation exception.
"""

import sys
from pathlib import Path
from datetime import datetime, timezone

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import pytest
from src.blackboard import (
    BlackboardEnvelope,
    LaneType,
    RoleType,
    enforce_write_acl,
    validate_envelope,
    ACLViolation,
)


class TestACLEnforcement:
    """Test ACL enforcement per locked specification"""
    
    # Valid combinations per LOCKED ACL mapping
    VALID_COMBINATIONS = [
        (LaneType.FACTS, RoleType.DETERMINISTIC_ENGINE),
        (LaneType.HYPOTHESES, RoleType.ANALYST_AGENT),
        (LaneType.ATTACKS, RoleType.CRITIC_AGENT),
        (LaneType.RESOLUTIONS, RoleType.MEDIATOR),
        (LaneType.FINAL, RoleType.JUDGE),
    ]
    
    def test_enforce_acl_allows_all_valid_writes(self):
        """Test that all valid lane+role combinations are allowed"""
        for lane, role in self.VALID_COMBINATIONS:
            envelope = BlackboardEnvelope(
                run_id="test_run",
                entry_id=f"test_{lane.value}_{role.value}",
                lane=lane,
                version=1,
                timestamp=datetime.now(timezone.utc),
                created_by="test_service",
                role=role,
            )
            
            # Should not raise
            enforce_write_acl(envelope)
            validate_envelope(envelope)
    
    def test_enforce_acl_blocks_analyst_writing_facts(self):
        """Test that analyst_agent cannot write to facts lane"""
        envelope = BlackboardEnvelope(
            run_id="test_run",
            entry_id="invalid_001",
            lane=LaneType.FACTS,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by="analyst_001",
            role=RoleType.ANALYST_AGENT,  # Wrong!
        )
        
        with pytest.raises(ACLViolation) as exc_info:
            enforce_write_acl(envelope)
        
        assert "analyst_agent" in str(exc_info.value)
        assert "facts" in str(exc_info.value)
        assert "deterministic_engine" in str(exc_info.value)
    
    def test_enforce_acl_blocks_judge_writing_hypotheses(self):
        """Test that judge cannot write to hypotheses lane"""
        envelope = BlackboardEnvelope(
            run_id="test_run",
            entry_id="invalid_002",
            lane=LaneType.HYPOTHESES,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by="judge_service",
            role=RoleType.JUDGE,  # Wrong!
        )
        
        with pytest.raises(ACLViolation) as exc_info:
            enforce_write_acl(envelope)
        
        assert "judge" in str(exc_info.value)
        assert "hypotheses" in str(exc_info.value)
    
    def test_enforce_acl_blocks_critic_writing_final(self):
        """Test that critic cannot write to final lane"""
        envelope = BlackboardEnvelope(
            run_id="test_run",
            entry_id="invalid_003",
            lane=LaneType.FINAL,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by="critic_002",
            role=RoleType.CRITIC_AGENT,  # Wrong!
        )
        
        with pytest.raises(ACLViolation) as exc_info:
            enforce_write_acl(envelope)
        
        assert "critic_agent" in str(exc_info.value)
        assert "final" in str(exc_info.value)
        assert "judge" in str(exc_info.value)
    
    def test_acl_violation_message_includes_allowed_roles(self):
        """Test that ACLViolation message lists allowed roles"""
        envelope = BlackboardEnvelope(
            run_id="test_run",
            entry_id="invalid_004",
            lane=LaneType.ATTACKS,
            version=1,
            timestamp=datetime.now(timezone.utc),
            created_by="mediator_service",
            role=RoleType.MEDIATOR,  # Wrong!
        )
        
        with pytest.raises(ACLViolation) as exc_info:
            enforce_write_acl(envelope)
        
        error_msg = str(exc_info.value)
        assert "Write blocked" in error_msg
        assert "critic_agent" in error_msg  # Should list correct role
    
    def test_all_invalid_combinations_blocked(self):
        """Test that all invalid lane+role combinations are blocked"""
        all_lanes = list(LaneType)
        all_roles = [
            RoleType.DETERMINISTIC_ENGINE,
            RoleType.ANALYST_AGENT,
            RoleType.CRITIC_AGENT,
            RoleType.MEDIATOR,
            RoleType.JUDGE,
        ]
        
        blocked_count = 0
        allowed_count = 0
        
        for lane in all_lanes:
            for role in all_roles:
                if (lane, role) in self.VALID_COMBINATIONS:
                    allowed_count += 1
                    continue
                
                envelope = BlackboardEnvelope(
                    run_id="test_run",
                    entry_id=f"test_{lane.value}_{role.value}",
                    lane=lane,
                    version=1,
                    timestamp=datetime.now(timezone.utc),
                    created_by="test_service",
                    role=role,
                )
                
                with pytest.raises(ACLViolation):
                    enforce_write_acl(envelope)
                
                blocked_count += 1
        
        # Should have 5 valid and 20 invalid combinations
        assert allowed_count == 5
        assert blocked_count == 20


def test_validate_envelope_runs_acl_check():
    """Test that validate_envelope includes ACL enforcement"""
    envelope = BlackboardEnvelope(
        run_id="test_run",
        entry_id="invalid_005",
        lane=LaneType.FACTS,
        version=1,
        timestamp=datetime.now(timezone.utc),  # Timezone-aware
        created_by="analyst_001",
        role=RoleType.ANALYST_AGENT,  # Wrong!
    )
    
    with pytest.raises(ACLViolation):
        validate_envelope(envelope)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
