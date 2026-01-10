"""
Safe Fallback Handler (ops.v1)

EPIC 7: Production Ops
Story 7.2: Error Handling + Safe Fallback Modes

This module handles error conditions with safe fallbacks:
- Benchmark unavailable → safe fallback
- Debate fails → UNRESOLVED + manual review
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field

from ..constants import ConsensusState


class FallbackMode(str, Enum):
    """
    Types of fallback modes.
    
    Story 7.2: Safe fallback modes.
    """
    BENCHMARK_UNAVAILABLE = "benchmark_unavailable"
    DEBATE_FAILED = "debate_failed"
    TIMEOUT = "timeout"
    DATA_QUALITY = "data_quality"
    AGENT_ERROR = "agent_error"
    VALIDATION_ERROR = "validation_error"


class FallbackResult(BaseModel):
    """
    Result of a fallback action.
    
    Story 7.2: Error handling + safe fallback.
    """
    
    mode: FallbackMode = Field(
        ...,
        description="Type of fallback activated"
    )
    
    triggered_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When fallback was triggered"
    )
    
    original_error: str = Field(
        ...,
        description="Original error message"
    )
    
    fallback_action: str = Field(
        ...,
        description="Action taken as fallback"
    )
    
    manual_review_required: bool = Field(
        default=True,
        description="Whether manual review is required"
    )
    
    consensus_state: ConsensusState = Field(
        default=ConsensusState.UNRESOLVED,
        description="Resulting consensus state"
    )
    
    context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional context about the fallback"
    )
    
    def to_log_entry(self) -> str:
        """Format as log entry."""
        return (
            f"[FALLBACK] {self.mode.value}: {self.original_error} | "
            f"Action: {self.fallback_action} | "
            f"Manual review: {self.manual_review_required}"
        )


class SafeFallbackHandler:
    """
    Handle error conditions with safe fallbacks.
    
    Story 7.2: Error Handling + Safe Fallback Modes.
    
    Key behaviors:
    - Benchmark unavailable → use fallback thresholds + manual review
    - Debate fails → UNRESOLVED + manual review
    - Timeout → partial results + manual review
    
    Example:
        >>> handler = SafeFallbackHandler()
        >>> result = handler.handle_benchmark_unavailable("Technology")
        >>> print(result.fallback_action)
    """
    
    def __init__(self):
        """Initialize fallback handler."""
        self._fallback_log: list = []
    
    def handle_benchmark_unavailable(
        self,
        sector: str,
        run_id: str = None,
    ) -> FallbackResult:
        """
        Handle missing benchmark data.
        
        AC: If benchmarks unavailable → safe fallback.
        
        Args:
            sector: Sector that was requested
            run_id: Optional run identifier
            
        Returns:
            FallbackResult with safe fallback action
        """
        result = FallbackResult(
            mode=FallbackMode.BENCHMARK_UNAVAILABLE,
            original_error=f"Benchmark data unavailable for sector: {sector}",
            fallback_action=f"Using ALL_SECTORS fallback thresholds for {sector}",
            manual_review_required=True,
            consensus_state=ConsensusState.WEIGHTED,
            context={
                "requested_sector": sector,
                "fallback_sector": "ALL_SECTORS",
                "run_id": run_id,
            },
        )
        
        self._fallback_log.append(result)
        return result
    
    def handle_debate_failure(
        self,
        error: Exception,
        run_id: str = None,
        partial_results: Dict[str, Any] = None,
    ) -> FallbackResult:
        """
        Handle debate orchestrator failure.
        
        AC: If debate fails → UNRESOLVED + manual review.
        
        Args:
            error: The exception that occurred
            run_id: Optional run identifier
            partial_results: Any partial results available
            
        Returns:
            FallbackResult with UNRESOLVED state
        """
        result = FallbackResult(
            mode=FallbackMode.DEBATE_FAILED,
            original_error=str(error),
            fallback_action="Setting state to UNRESOLVED, flagging for manual review",
            manual_review_required=True,
            consensus_state=ConsensusState.UNRESOLVED,
            context={
                "error_type": type(error).__name__,
                "run_id": run_id,
                "has_partial_results": partial_results is not None,
            },
        )
        
        self._fallback_log.append(result)
        return result
    
    def handle_timeout(
        self,
        run_id: str,
        timeout_seconds: float,
        stage: str = "debate",
    ) -> FallbackResult:
        """
        Handle timeout condition.
        
        Args:
            run_id: Run identifier
            timeout_seconds: How long before timeout
            stage: What stage timed out
            
        Returns:
            FallbackResult
        """
        result = FallbackResult(
            mode=FallbackMode.TIMEOUT,
            original_error=f"Timeout after {timeout_seconds}s in {stage}",
            fallback_action=f"Using partial results from {stage}, flagging for manual review",
            manual_review_required=True,
            consensus_state=ConsensusState.UNRESOLVED,
            context={
                "run_id": run_id,
                "timeout_seconds": timeout_seconds,
                "stage": stage,
            },
        )
        
        self._fallback_log.append(result)
        return result
    
    def handle_data_quality(
        self,
        quality_score: float,
        threshold: float = 0.5,
        run_id: str = None,
    ) -> FallbackResult:
        """
        Handle low data quality.
        
        Args:
            quality_score: Current quality score
            threshold: Minimum acceptable quality
            run_id: Optional run identifier
            
        Returns:
            FallbackResult
        """
        result = FallbackResult(
            mode=FallbackMode.DATA_QUALITY,
            original_error=f"Data quality {quality_score:.2f} below threshold {threshold}",
            fallback_action="Proceeding with reduced confidence, flagging for manual review",
            manual_review_required=True,
            consensus_state=ConsensusState.WEIGHTED,
            context={
                "quality_score": quality_score,
                "threshold": threshold,
                "run_id": run_id,
            },
        )
        
        self._fallback_log.append(result)
        return result
    
    def handle_agent_error(
        self,
        agent_id: str,
        error: Exception,
        run_id: str = None,
    ) -> FallbackResult:
        """
        Handle agent-level error.
        
        Args:
            agent_id: Agent that failed
            error: The exception
            run_id: Optional run identifier
            
        Returns:
            FallbackResult
        """
        result = FallbackResult(
            mode=FallbackMode.AGENT_ERROR,
            original_error=f"Agent {agent_id} failed: {error}",
            fallback_action=f"Skipping {agent_id} contributions, flagging for manual review",
            manual_review_required=True,
            consensus_state=ConsensusState.WEIGHTED,
            context={
                "agent_id": agent_id,
                "error_type": type(error).__name__,
                "run_id": run_id,
            },
        )
        
        self._fallback_log.append(result)
        return result
    
    def get_fallback_log(self) -> list:
        """Get all fallbacks that occurred."""
        return self._fallback_log.copy()
    
    def clear_log(self) -> None:
        """Clear the fallback log."""
        self._fallback_log.clear()
