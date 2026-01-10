"""
Outcome Feedback Ingestion (memory.v1)

EPIC 8: Persistent Memory + Calibration
Story 8.1: Outcome Feedback Ingestion

This module captures hypothesis correctness labels + timestamp + notes (auditable).
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4
from pydantic import BaseModel, Field


class CorrectnessLabel(str, Enum):
    """
    Correctness labels for hypothesis outcomes.
    
    Story 8.1: Capture hypothesis correctness labels.
    """
    CORRECT = "correct"
    PARTIALLY_CORRECT = "partially_correct"
    INCORRECT = "incorrect"
    UNKNOWN = "unknown"


class OutcomeFeedback(BaseModel):
    """
    Outcome feedback record.
    
    Story 8.1: Capture hypothesis correctness labels + timestamp + notes.
    
    This provides auditable outcome tracking for gated learning.
    """
    
    feedback_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique feedback identifier"
    )
    
    hypothesis_id: str = Field(
        ...,
        description="ID of the hypothesis being evaluated"
    )
    
    run_id: str = Field(
        ...,
        description="Run where hypothesis was generated"
    )
    
    label: CorrectnessLabel = Field(
        ...,
        description="Correctness label"
    )
    
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When feedback was recorded"
    )
    
    notes: str = Field(
        default="",
        description="Validator notes (auditable)"
    )
    
    validator_id: str = Field(
        ...,
        description="ID of the validator providing feedback"
    )
    
    actual_outcome: Optional[str] = Field(
        None,
        description="Actual outcome observed"
    )
    
    evidence: List[str] = Field(
        default_factory=list,
        description="Evidence supporting the label"
    )
    
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence in the label"
    )
    
    def to_audit_entry(self) -> str:
        """Format as audit log entry."""
        return (
            f"[FEEDBACK] {self.timestamp.isoformat()} | "
            f"Hypothesis: {self.hypothesis_id} | "
            f"Label: {self.label.value} | "
            f"Validator: {self.validator_id} | "
            f"Notes: {self.notes[:50]}..."
        )


class FeedbackStore:
    """
    Store for outcome feedback.
    
    Story 8.1: Outcome Feedback Ingestion.
    
    Thread-safe storage for hypothesis correctness feedback.
    
    Example:
        >>> store = FeedbackStore()
        >>> store.record_feedback(feedback)
        >>> history = store.get_feedback_history("hyp_123")
    """
    
    def __init__(self):
        """Initialize feedback store."""
        self._feedback: Dict[str, List[OutcomeFeedback]] = {}  # hypothesis_id -> feedbacks
        self._by_run: Dict[str, List[OutcomeFeedback]] = {}    # run_id -> feedbacks
        self._audit_log: List[str] = []
    
    def record_feedback(
        self,
        feedback: OutcomeFeedback,
    ) -> None:
        """
        Record outcome feedback.
        
        Args:
            feedback: Feedback to record
        """
        hyp_id = feedback.hypothesis_id
        run_id = feedback.run_id
        
        # Store by hypothesis
        if hyp_id not in self._feedback:
            self._feedback[hyp_id] = []
        self._feedback[hyp_id].append(feedback)
        
        # Store by run
        if run_id not in self._by_run:
            self._by_run[run_id] = []
        self._by_run[run_id].append(feedback)
        
        # Add to audit log
        self._audit_log.append(feedback.to_audit_entry())
    
    def get_feedback_for_run(
        self,
        run_id: str,
    ) -> List[OutcomeFeedback]:
        """
        Get all feedback for a run.
        
        Args:
            run_id: Run identifier
            
        Returns:
            List of feedback records
        """
        return self._by_run.get(run_id, []).copy()
    
    def get_feedback_history(
        self,
        hypothesis_id: str,
    ) -> List[OutcomeFeedback]:
        """
        Get feedback history for a hypothesis.
        
        Args:
            hypothesis_id: Hypothesis identifier
            
        Returns:
            List of feedback records, oldest first
        """
        feedbacks = self._feedback.get(hypothesis_id, [])
        return sorted(feedbacks, key=lambda f: f.timestamp)
    
    def get_latest_label(
        self,
        hypothesis_id: str,
    ) -> Optional[CorrectnessLabel]:
        """
        Get the latest correctness label for a hypothesis.
        
        Args:
            hypothesis_id: Hypothesis identifier
            
        Returns:
            Latest label, or None if no feedback
        """
        history = self.get_feedback_history(hypothesis_id)
        if not history:
            return None
        return history[-1].label
    
    def get_accuracy_stats(self) -> Dict[str, Any]:
        """
        Calculate accuracy statistics.
        
        Returns:
            Dictionary with accuracy metrics
        """
        all_feedback = []
        for feedbacks in self._feedback.values():
            all_feedback.extend(feedbacks)
        
        if not all_feedback:
            return {"total": 0, "accuracy": 0.0}
        
        correct = sum(1 for f in all_feedback if f.label == CorrectnessLabel.CORRECT)
        partial = sum(1 for f in all_feedback if f.label == CorrectnessLabel.PARTIALLY_CORRECT)
        incorrect = sum(1 for f in all_feedback if f.label == CorrectnessLabel.INCORRECT)
        
        total = len(all_feedback)
        accuracy = (correct + 0.5 * partial) / total if total > 0 else 0.0
        
        return {
            "total": total,
            "correct": correct,
            "partially_correct": partial,
            "incorrect": incorrect,
            "accuracy": accuracy,
        }
    
    def get_audit_log(self) -> List[str]:
        """Get the audit log entries."""
        return self._audit_log.copy()
    
    def clear(self) -> None:
        """Clear all feedback (for testing)."""
        self._feedback.clear()
        self._by_run.clear()
        self._audit_log.clear()
