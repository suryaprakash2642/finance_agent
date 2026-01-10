"""
Test Suite for EPIC 8: Persistent Memory + Calibration (Gated Learning)

Stories:
- 8.1: Outcome Feedback Ingestion
- 8.2: Pattern Library + Similarity Recall (Warnings Only)
- 8.3: Decay/Forgetting Policy
"""

import pytest
from datetime import datetime, timezone, timedelta
from uuid import uuid4

from src.blackboard import (
    # Feedback (Story 8.1)
    CorrectnessLabel,
    OutcomeFeedback,
    FeedbackStore,
    # Patterns (Story 8.2)
    Pattern,
    PatternWarning,
    PatternLibrary,
    # Decay (Story 8.3)
    DecayPolicy,
    DecayResult,
    DecayManager,
)


# ============================================================================
# STORY 8.1: FEEDBACK TESTS
# ============================================================================

class TestCorrectnessLabel:
    """Test CorrectnessLabel enum."""
    
    def test_all_labels_defined(self):
        """All labels exist."""
        assert CorrectnessLabel.CORRECT
        assert CorrectnessLabel.PARTIALLY_CORRECT
        assert CorrectnessLabel.INCORRECT
        assert CorrectnessLabel.UNKNOWN


class TestOutcomeFeedback:
    """Test OutcomeFeedback model."""
    
    def test_feedback_creation(self):
        """Feedback created with required fields."""
        feedback = OutcomeFeedback(
            hypothesis_id="h1",
            run_id="run_1",
            label=CorrectnessLabel.CORRECT,
            validator_id="analyst_1",
            notes="Hypothesis was accurate",
        )
        
        assert feedback.hypothesis_id == "h1"
        assert feedback.label == CorrectnessLabel.CORRECT
        assert feedback.timestamp is not None
    
    def test_audit_entry(self):
        """Audit entry formatted correctly."""
        feedback = OutcomeFeedback(
            hypothesis_id="h1",
            run_id="run_1",
            label=CorrectnessLabel.INCORRECT,
            validator_id="analyst_1",
            notes="Test note",
        )
        
        entry = feedback.to_audit_entry()
        
        assert "[FEEDBACK]" in entry
        assert "h1" in entry
        assert "incorrect" in entry


class TestFeedbackStore:
    """Test FeedbackStore class."""
    
    def test_record_feedback(self):
        """Feedback recorded correctly."""
        store = FeedbackStore()
        
        feedback = OutcomeFeedback(
            hypothesis_id="h1",
            run_id="run_1",
            label=CorrectnessLabel.CORRECT,
            validator_id="analyst_1",
        )
        
        store.record_feedback(feedback)
        
        history = store.get_feedback_history("h1")
        assert len(history) == 1
        assert history[0].label == CorrectnessLabel.CORRECT
    
    def test_get_feedback_for_run(self):
        """Feedback retrieved by run."""
        store = FeedbackStore()
        
        store.record_feedback(OutcomeFeedback(
            hypothesis_id="h1",
            run_id="run_1",
            label=CorrectnessLabel.CORRECT,
            validator_id="v1",
        ))
        store.record_feedback(OutcomeFeedback(
            hypothesis_id="h2",
            run_id="run_1",
            label=CorrectnessLabel.INCORRECT,
            validator_id="v1",
        ))
        
        feedbacks = store.get_feedback_for_run("run_1")
        
        assert len(feedbacks) == 2
    
    def test_get_latest_label(self):
        """Latest label retrieved correctly."""
        store = FeedbackStore()
        
        store.record_feedback(OutcomeFeedback(
            hypothesis_id="h1",
            run_id="run_1",
            label=CorrectnessLabel.INCORRECT,
            validator_id="v1",
        ))
        store.record_feedback(OutcomeFeedback(
            hypothesis_id="h1",
            run_id="run_2",
            label=CorrectnessLabel.CORRECT,
            validator_id="v1",
        ))
        
        label = store.get_latest_label("h1")
        
        assert label == CorrectnessLabel.CORRECT
    
    def test_accuracy_stats(self):
        """Accuracy stats calculated correctly."""
        store = FeedbackStore()
        
        store.record_feedback(OutcomeFeedback(
            hypothesis_id="h1", run_id="r1",
            label=CorrectnessLabel.CORRECT, validator_id="v1",
        ))
        store.record_feedback(OutcomeFeedback(
            hypothesis_id="h2", run_id="r1",
            label=CorrectnessLabel.INCORRECT, validator_id="v1",
        ))
        
        stats = store.get_accuracy_stats()
        
        assert stats["total"] == 2
        assert stats["correct"] == 1
        assert stats["incorrect"] == 1


# ============================================================================
# STORY 8.2: PATTERN TESTS
# ============================================================================

class TestPattern:
    """Test Pattern model."""
    
    def test_pattern_creation(self):
        """Pattern created with required fields."""
        pattern = Pattern(
            sector="Technology",
            key_metrics={"debt_to_equity": 2.0, "revenue_growth": 0.15},
            outcome=CorrectnessLabel.CORRECT,
        )
        
        assert pattern.sector == "Technology"
        assert pattern.weight == 1.0


class TestPatternWarning:
    """Test PatternWarning model."""
    
    def test_warning_creation(self):
        """Warning created with required fields."""
        warning = PatternWarning(
            pattern_id="p1",
            similarity_score=0.85,
            warning_message="Similar case was incorrect",
            is_guardrail=True,
            past_outcome=CorrectnessLabel.INCORRECT,
        )
        
        assert warning.is_guardrail is True
        assert warning.similarity_score == 0.85


class TestPatternLibrary:
    """Test PatternLibrary class."""
    
    def test_add_pattern(self):
        """Pattern added to library."""
        library = PatternLibrary()
        
        pattern = Pattern(
            sector="Technology",
            key_metrics={"revenue_growth": 0.10},
            outcome=CorrectnessLabel.CORRECT,
        )
        
        library.add_pattern(pattern)
        
        patterns = library.get_patterns_by_sector("Technology")
        assert len(patterns) == 1
    
    def test_find_similar(self):
        """Similar patterns found."""
        library = PatternLibrary()
        
        library.add_pattern(Pattern(
            sector="Technology",
            key_metrics={"revenue_growth": 0.10, "margin": 0.20},
            outcome=CorrectnessLabel.INCORRECT,
        ))
        
        # Very similar metrics
        warnings = library.find_similar(
            metrics={"revenue_growth": 0.11, "margin": 0.21},
            sector="Technology",
        )
        
        assert len(warnings) >= 1
        assert warnings[0].is_guardrail is True
    
    def test_get_guardrails(self):
        """Guardrails returned as warnings only."""
        library = PatternLibrary()
        
        library.add_pattern(Pattern(
            sector="Finance",
            key_metrics={"leverage": 3.0},
            outcome=CorrectnessLabel.INCORRECT,
        ))
        
        guardrails = library.get_guardrails(
            metrics={"leverage": 3.1},
            sector="Finance",
        )
        
        assert len(guardrails) >= 1
        assert "CAUTION" in guardrails[0] or "⚠️" in guardrails[0]


# ============================================================================
# STORY 8.3: DECAY TESTS
# ============================================================================

class TestDecayPolicy:
    """Test DecayPolicy model."""
    
    def test_default_policy(self):
        """Default policy values set."""
        policy = DecayPolicy()
        
        assert policy.max_age_days == 365
        assert policy.half_life_days == 90
        assert policy.min_relevance == 0.1


class TestDecayResult:
    """Test DecayResult model."""
    
    def test_result_creation(self):
        """Result created with required fields."""
        result = DecayResult(
            pattern_id="p1",
            original_weight=1.0,
            decayed_weight=0.5,
            is_stale=False,
            days_since_creation=90,
        )
        
        assert result.decayed_weight == 0.5
        assert result.is_stale is False


class TestDecayManager:
    """Test DecayManager class."""
    
    def test_calculate_decay_fresh(self):
        """Fresh pattern has high weight."""
        manager = DecayManager()
        
        pattern = Pattern(
            sector="Tech",
            key_metrics={"x": 1.0},
            outcome=CorrectnessLabel.CORRECT,
            created_at=datetime.now(timezone.utc),
        )
        
        result = manager.calculate_decay(pattern)
        
        assert result.decayed_weight > 0.9
        assert result.is_stale is False
    
    def test_calculate_decay_old(self):
        """Old pattern has low weight."""
        manager = DecayManager()
        
        old_date = datetime.now(timezone.utc) - timedelta(days=365)
        pattern = Pattern(
            sector="Tech",
            key_metrics={"x": 1.0},
            outcome=CorrectnessLabel.CORRECT,
            created_at=old_date,
        )
        
        result = manager.calculate_decay(pattern)
        
        assert result.decayed_weight < 0.2
        assert result.is_stale is True
    
    def test_flag_stale_patterns(self):
        """Stale patterns flagged correctly."""
        manager = DecayManager()
        library = PatternLibrary()
        
        # Add old pattern
        old_date = datetime.now(timezone.utc) - timedelta(days=400)
        library.add_pattern(Pattern(
            pattern_id="old_1",
            sector="Tech",
            key_metrics={"x": 1.0},
            outcome=CorrectnessLabel.CORRECT,
            created_at=old_date,
        ))
        
        stale_ids = manager.flag_stale_patterns(library)
        
        assert "old_1" in stale_ids
    
    def test_flag_stale_benchmarks(self):
        """Stale benchmarks flagged correctly."""
        manager = DecayManager()
        
        old_date = datetime.now(timezone.utc) - timedelta(days=400)
        benchmarks = {
            "sector_a": {"updated_at": old_date.isoformat()},
            "sector_b": {"updated_at": datetime.now(timezone.utc).isoformat()},
        }
        
        stale = manager.flag_stale_benchmarks(benchmarks)
        
        assert "sector_a" in stale
        assert "sector_b" not in stale


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestMemoryIntegration:
    """Integration tests for memory system."""
    
    def test_feedback_to_pattern_flow(self):
        """Full flow: feedback → pattern → decay check."""
        # Record feedback
        store = FeedbackStore()
        store.record_feedback(OutcomeFeedback(
            hypothesis_id="h1",
            run_id="r1",
            label=CorrectnessLabel.INCORRECT,
            validator_id="v1",
            notes="High leverage led to downgrade",
        ))
        
        # Create pattern from feedback
        library = PatternLibrary()
        library.add_pattern(Pattern(
            sector="Finance",
            key_metrics={"leverage": 4.0, "icr": 1.2},
            outcome=store.get_latest_label("h1"),
            hypothesis_summary="High leverage hypothesis",
        ))
        
        # Check for warnings
        warnings = library.find_similar(
            metrics={"leverage": 4.2, "icr": 1.1},
            sector="Finance",
        )
        
        assert len(warnings) >= 1
        assert warnings[0].past_outcome == CorrectnessLabel.INCORRECT
    
    def test_imports_from_blackboard(self):
        """All memory exports accessible from blackboard."""
        from src.blackboard import (
            CorrectnessLabel,
            OutcomeFeedback,
            FeedbackStore,
            Pattern,
            PatternWarning,
            PatternLibrary,
            DecayPolicy,
            DecayResult,
            DecayManager,
        )
        
        assert FeedbackStore
        assert PatternLibrary
        assert DecayManager
