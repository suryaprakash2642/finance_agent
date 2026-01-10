"""
Decay/Forgetting Policy (memory.v1)

EPIC 8: Persistent Memory + Calibration
Story 8.3: Decay/Forgetting Policy

This module implements stale pattern decay and flags outdated patterns/benchmarks.
"""

import math
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from .patterns import Pattern, PatternLibrary


class DecayPolicy(BaseModel):
    """
    Configuration for pattern decay.
    
    Story 8.3: Decay/Forgetting Policy.
    """
    
    max_age_days: int = Field(
        default=365,
        ge=1,
        description="Maximum age before pattern is fully stale"
    )
    
    half_life_days: int = Field(
        default=90,
        ge=1,
        description="Days for pattern weight to decay to 50%"
    )
    
    min_relevance: float = Field(
        default=0.1,
        ge=0.0,
        le=1.0,
        description="Minimum relevance before flagging as stale"
    )
    
    recent_match_boost: float = Field(
        default=0.2,
        ge=0.0,
        le=0.5,
        description="Relevance boost for recent matches"
    )


class DecayResult(BaseModel):
    """
    Result of decay calculation.
    
    Story 8.3: Stale patterns decay.
    """
    
    pattern_id: str = Field(
        ...,
        description="Pattern identifier"
    )
    
    original_weight: float = Field(
        ...,
        description="Weight before decay"
    )
    
    decayed_weight: float = Field(
        ...,
        description="Weight after decay"
    )
    
    is_stale: bool = Field(
        ...,
        description="Whether pattern is flagged as stale"
    )
    
    days_since_creation: int = Field(
        ...,
        description="Days since pattern was created"
    )
    
    days_since_match: Optional[int] = Field(
        None,
        description="Days since last match (if any)"
    )
    
    recommendation: str = Field(
        default="",
        description="Recommendation for handling"
    )


class DecayManager:
    """
    Manage pattern and benchmark decay.
    
    Story 8.3: Decay/Forgetting Policy.
    
    Key behaviors:
    - Patterns decay over time (exponential decay)
    - Recent matches boost relevance
    - Stale patterns flagged for review
    - Outdated benchmarks flagged
    
    Example:
        >>> manager = DecayManager()
        >>> result = manager.calculate_decay(pattern)
        >>> if result.is_stale:
        ...     print("Pattern needs review")
    """
    
    def __init__(self, policy: DecayPolicy = None):
        """
        Initialize decay manager.
        
        Args:
            policy: Decay policy configuration
        """
        self.policy = policy or DecayPolicy()
    
    def calculate_decay(
        self,
        pattern: Pattern,
        reference_time: datetime = None,
    ) -> DecayResult:
        """
        Calculate decay for a pattern.
        
        Story 8.3: Stale patterns decay.
        
        Uses exponential decay with half-life:
        weight = original * (0.5 ^ (days / half_life))
        
        Args:
            pattern: Pattern to calculate decay for
            reference_time: Reference time (default: now)
            
        Returns:
            DecayResult with decayed weight
        """
        now = reference_time or datetime.now(timezone.utc)
        
        # Calculate days since creation
        days_since_creation = (now - pattern.created_at).days
        
        # Calculate days since match
        days_since_match = None
        if pattern.last_matched:
            days_since_match = (now - pattern.last_matched).days
        
        # Exponential decay
        half_life = self.policy.half_life_days
        decay_factor = math.pow(0.5, days_since_creation / half_life)
        
        # Apply recent match boost
        if days_since_match is not None and days_since_match < 30:
            boost = self.policy.recent_match_boost * (1 - days_since_match / 30)
            decay_factor = min(1.0, decay_factor + boost)
        
        # Calculate decayed weight
        original_weight = pattern.weight
        decayed_weight = original_weight * decay_factor
        
        # Check if stale
        is_stale = (
            decayed_weight < self.policy.min_relevance or
            days_since_creation > self.policy.max_age_days
        )
        
        # Generate recommendation
        if is_stale:
            if days_since_creation > self.policy.max_age_days:
                recommendation = "Pattern exceeded max age - consider archiving"
            else:
                recommendation = "Pattern relevance too low - consider refreshing"
        elif decayed_weight < 0.3:
            recommendation = "Pattern relevance declining - monitor"
        else:
            recommendation = "Pattern still relevant"
        
        return DecayResult(
            pattern_id=pattern.pattern_id,
            original_weight=original_weight,
            decayed_weight=decayed_weight,
            is_stale=is_stale,
            days_since_creation=days_since_creation,
            days_since_match=days_since_match,
            recommendation=recommendation,
        )
    
    def flag_stale_patterns(
        self,
        library: PatternLibrary,
        reference_time: datetime = None,
    ) -> List[str]:
        """
        Flag stale patterns in a library.
        
        Story 8.3: Stale patterns decay.
        
        Args:
            library: Pattern library to check
            reference_time: Reference time (default: now)
            
        Returns:
            List of stale pattern IDs
        """
        stale_ids = []
        
        for pattern in library.get_all_patterns():
            result = self.calculate_decay(pattern, reference_time)
            if result.is_stale:
                stale_ids.append(pattern.pattern_id)
        
        return stale_ids
    
    def flag_stale_benchmarks(
        self,
        benchmarks: Dict[str, Any],
        max_age_days: int = None,
        reference_time: datetime = None,
    ) -> List[str]:
        """
        Flag stale benchmarks.
        
        Story 8.3: Outdated patterns/benchmarks flagged.
        
        Args:
            benchmarks: Dictionary of benchmark data with 'updated_at' field
            max_age_days: Maximum age for benchmarks
            reference_time: Reference time (default: now)
            
        Returns:
            List of stale benchmark keys
        """
        now = reference_time or datetime.now(timezone.utc)
        max_age = max_age_days or self.policy.max_age_days
        stale = []
        
        for key, benchmark in benchmarks.items():
            # Check for updated_at field
            updated_at = None
            if isinstance(benchmark, dict):
                updated_at = benchmark.get("updated_at")
            elif hasattr(benchmark, "updated_at"):
                updated_at = benchmark.updated_at
            
            if updated_at is None:
                # No date = potentially stale
                stale.append(key)
                continue
            
            # Parse datetime if string
            if isinstance(updated_at, str):
                try:
                    updated_at = datetime.fromisoformat(updated_at.replace("Z", "+00:00"))
                except ValueError:
                    stale.append(key)
                    continue
            
            # Check age
            days_old = (now - updated_at).days
            if days_old > max_age:
                stale.append(key)
        
        return stale
    
    def apply_decay_to_library(
        self,
        library: PatternLibrary,
        reference_time: datetime = None,
    ) -> int:
        """
        Apply decay to all patterns in a library.
        
        Args:
            library: Pattern library to update
            reference_time: Reference time (default: now)
            
        Returns:
            Number of patterns updated
        """
        updated = 0
        
        for pattern in library.get_all_patterns():
            result = self.calculate_decay(pattern, reference_time)
            if result.decayed_weight != pattern.weight:
                pattern.weight = result.decayed_weight
                updated += 1
        
        return updated
    
    def get_decay_report(
        self,
        library: PatternLibrary,
    ) -> str:
        """
        Generate decay report for a library.
        
        Args:
            library: Pattern library
            
        Returns:
            Formatted report string
        """
        patterns = library.get_all_patterns()
        if not patterns:
            return "No patterns in library."
        
        results = [self.calculate_decay(p) for p in patterns]
        stale_count = sum(1 for r in results if r.is_stale)
        declining = sum(1 for r in results if r.decayed_weight < 0.5 and not r.is_stale)
        
        lines = [
            "Pattern Decay Report",
            "=" * 30,
            f"Total patterns: {len(patterns)}",
            f"Stale: {stale_count}",
            f"Declining: {declining}",
            f"Healthy: {len(patterns) - stale_count - declining}",
        ]
        
        if stale_count > 0:
            lines.append("\nStale patterns:")
            for r in results:
                if r.is_stale:
                    lines.append(f"  - {r.pattern_id}: {r.recommendation}")
        
        return "\n".join(lines)
