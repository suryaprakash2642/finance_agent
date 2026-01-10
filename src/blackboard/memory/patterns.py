"""
Pattern Library + Similarity Recall (memory.v1)

EPIC 8: Persistent Memory + Calibration
Story 8.2: Pattern Library + Similarity Recall (Warnings Only)

This module provides guardrail hints/warnings based on similar past cases.
KEY: Warnings only, NOT hard overrides (no contamination).
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4
from pydantic import BaseModel, Field

from .feedback import CorrectnessLabel


class Pattern(BaseModel):
    """
    Stored pattern from past analysis.
    
    Story 8.2: Pattern library for similarity recall.
    """
    
    pattern_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="Unique pattern identifier"
    )
    
    sector: str = Field(
        ...,
        description="Sector this pattern applies to"
    )
    
    key_metrics: Dict[str, float] = Field(
        ...,
        description="Key metrics defining this pattern"
    )
    
    outcome: CorrectnessLabel = Field(
        ...,
        description="Outcome of the original hypothesis"
    )
    
    hypothesis_summary: str = Field(
        default="",
        description="Summary of the original hypothesis"
    )
    
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="When pattern was created"
    )
    
    last_matched: Optional[datetime] = Field(
        None,
        description="Last time this pattern was matched"
    )
    
    match_count: int = Field(
        default=0,
        description="Number of times pattern was matched"
    )
    
    weight: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Pattern weight (affected by decay)"
    )


class PatternWarning(BaseModel):
    """
    Warning generated from pattern matching.
    
    Story 8.2: Provide guardrail hints/warnings, NOT hard overrides.
    """
    
    pattern_id: str = Field(
        ...,
        description="ID of the matching pattern"
    )
    
    similarity_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="How similar the current case is (0-1)"
    )
    
    warning_message: str = Field(
        ...,
        description="Warning message for the analyst"
    )
    
    is_guardrail: bool = Field(
        default=True,
        description="True = hint only, never hard override"
    )
    
    past_outcome: CorrectnessLabel = Field(
        ...,
        description="What happened in the similar case"
    )
    
    key_differences: List[str] = Field(
        default_factory=list,
        description="Key differences from the pattern"
    )


class PatternLibrary:
    """
    Library of patterns for similarity recall.
    
    Story 8.2: Pattern Library + Similarity Recall.
    
    KEY PRINCIPLE: Warnings only, not hard overrides.
    
    Example:
        >>> library = PatternLibrary()
        >>> library.add_pattern(pattern)
        >>> warnings = library.find_similar(metrics, sector)
    """
    
    # Similarity thresholds
    HIGH_SIMILARITY = 0.8
    MEDIUM_SIMILARITY = 0.6
    MIN_SIMILARITY = 0.5
    
    def __init__(self):
        """Initialize pattern library."""
        self._patterns: Dict[str, Pattern] = {}
        self._by_sector: Dict[str, List[str]] = {}  # sector -> pattern_ids
    
    def add_pattern(self, pattern: Pattern) -> None:
        """
        Add a pattern to the library.
        
        Args:
            pattern: Pattern to add
        """
        self._patterns[pattern.pattern_id] = pattern
        
        sector = pattern.sector
        if sector not in self._by_sector:
            self._by_sector[sector] = []
        self._by_sector[sector].append(pattern.pattern_id)
    
    def find_similar(
        self,
        metrics: Dict[str, float],
        sector: str,
        min_similarity: float = None,
    ) -> List[PatternWarning]:
        """
        Find similar patterns and generate warnings.
        
        Story 8.2: Retrieve similar past cases.
        
        Args:
            metrics: Current case metrics
            sector: Current sector
            min_similarity: Minimum similarity threshold
            
        Returns:
            List of PatternWarning (hints only, no overrides)
        """
        min_sim = min_similarity or self.MIN_SIMILARITY
        warnings = []
        
        # Get patterns for sector
        pattern_ids = self._by_sector.get(sector, [])
        
        for pid in pattern_ids:
            pattern = self._patterns.get(pid)
            if not pattern:
                continue
            
            # Calculate similarity
            similarity = self._calculate_similarity(metrics, pattern.key_metrics)
            
            if similarity >= min_sim:
                # Generate warning (hint only)
                warning = self._create_warning(pattern, similarity, metrics)
                warnings.append(warning)
                
                # Update pattern stats
                pattern.last_matched = datetime.now(timezone.utc)
                pattern.match_count += 1
        
        # Sort by similarity (highest first)
        warnings.sort(key=lambda w: w.similarity_score, reverse=True)
        
        return warnings
    
    def _calculate_similarity(
        self,
        current: Dict[str, float],
        pattern: Dict[str, float],
    ) -> float:
        """Calculate similarity between metric sets."""
        if not pattern or not current:
            return 0.0
        
        # Find common keys
        common_keys = set(current.keys()) & set(pattern.keys())
        if not common_keys:
            return 0.0
        
        # Normalized similarity for each metric
        similarities = []
        for key in common_keys:
            curr_val = current[key]
            patt_val = pattern[key]
            
            # Avoid division by zero
            if patt_val == 0 and curr_val == 0:
                similarities.append(1.0)
            elif patt_val == 0:
                similarities.append(0.0)
            else:
                # Similarity based on relative difference
                diff = abs(curr_val - patt_val) / abs(patt_val)
                sim = max(0.0, 1.0 - diff)
                similarities.append(sim)
        
        # Average similarity
        return sum(similarities) / len(similarities) if similarities else 0.0
    
    def _create_warning(
        self,
        pattern: Pattern,
        similarity: float,
        current_metrics: Dict[str, float],
    ) -> PatternWarning:
        """Create a warning from a pattern match."""
        # Build warning message based on past outcome
        if pattern.outcome == CorrectnessLabel.INCORRECT:
            msg = f"⚠️ CAUTION: Similar case in {pattern.sector} was INCORRECT"
        elif pattern.outcome == CorrectnessLabel.PARTIALLY_CORRECT:
            msg = f"⚡ NOTE: Similar case in {pattern.sector} was partially correct"
        else:
            msg = f"✓ Similar case in {pattern.sector} was correct"
        
        # Find key differences
        differences = []
        for key, patt_val in pattern.key_metrics.items():
            curr_val = current_metrics.get(key)
            if curr_val is not None and patt_val != 0:
                diff_pct = (curr_val - patt_val) / abs(patt_val) * 100
                if abs(diff_pct) > 20:
                    differences.append(f"{key}: {diff_pct:+.1f}% vs pattern")
        
        return PatternWarning(
            pattern_id=pattern.pattern_id,
            similarity_score=similarity,
            warning_message=msg,
            is_guardrail=True,  # Always hint only
            past_outcome=pattern.outcome,
            key_differences=differences,
        )
    
    def get_guardrails(
        self,
        metrics: Dict[str, float],
        sector: str,
    ) -> List[str]:
        """
        Get guardrail warnings as simple strings.
        
        Story 8.2: Provide guardrail hints/warnings.
        
        Args:
            metrics: Current case metrics
            sector: Current sector
            
        Returns:
            List of warning strings (hints only)
        """
        warnings = self.find_similar(metrics, sector)
        return [w.warning_message for w in warnings if w.past_outcome == CorrectnessLabel.INCORRECT]
    
    def get_pattern(self, pattern_id: str) -> Optional[Pattern]:
        """Get a pattern by ID."""
        return self._patterns.get(pattern_id)
    
    def get_all_patterns(self) -> List[Pattern]:
        """Get all patterns."""
        return list(self._patterns.values())
    
    def get_patterns_by_sector(self, sector: str) -> List[Pattern]:
        """Get all patterns for a sector."""
        pattern_ids = self._by_sector.get(sector, [])
        return [self._patterns[pid] for pid in pattern_ids if pid in self._patterns]
    
    def clear(self) -> None:
        """Clear all patterns (for testing)."""
        self._patterns.clear()
        self._by_sector.clear()
