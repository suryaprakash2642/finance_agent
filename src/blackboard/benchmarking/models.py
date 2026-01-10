"""
Benchmarking Models (benchmark.v1)

EPIC 2: Sector-Aware Intelligence
Story 2.1: Benchmark Adapter (Data + Provenance)
Story 2.2: Threshold Profile Generator
Story 2.3: Fallback Logic

This module defines Pydantic models for:
- Benchmark source and provenance tracking
- Sector benchmark data with distributions
- Threshold profiles (p50/p75/p90 per ratio)
- Fallback results with staleness flags

INTEGRATION:
- Follows blackboard envelope patterns from models.py
- DataQuality integration for staleness signaling
"""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator


# ============================================================================
# ENUMS
# ============================================================================

class BenchmarkSource(str, Enum):
    """
    Source type for benchmark data.
    
    Used for provenance tracking and fallback prioritization.
    """
    STATIC_V1 = "static_v1"       # Hardcoded fallback benchmarks
    FILE_FEED = "file_feed"       # CSV/JSON file-based feed
    API = "api"                   # External API source (future)
    CACHED = "cached"             # From cache/last-known


class FallbackType(str, Enum):
    """
    Type of fallback applied when primary benchmark unavailable.
    
    Determines warning level and staleness behavior.
    """
    NONE = "none"                       # Primary data available
    PROXY_SECTOR = "proxy_sector"       # Using related sector as proxy
    CONSERVATIVE = "conservative"       # Using safe default thresholds
    LAST_KNOWN = "last_known"           # Using stale data with warning


# ============================================================================
# PROVENANCE MODELS
# ============================================================================

class BenchmarkProvenance(BaseModel):
    """
    Provenance metadata for benchmark data.
    
    Provides complete audit trail for regulatory compliance
    and debugging. Every benchmark lookup records this.
    
    Example:
        >>> prov = BenchmarkProvenance(
        ...     source=BenchmarkSource.FILE_FEED,
        ...     source_id="sector_medians_2024Q4.csv",
        ...     fetched_at=datetime.now(timezone.utc),
        ...     data_version="2024Q4",
        ...     sector_code="TECH",
        ... )
    """
    
    source: BenchmarkSource = Field(
        ...,
        description="Type of data source used"
    )
    
    source_id: str = Field(
        ...,
        description="Identifier for source (file path, API endpoint, 'static_v1')"
    )
    
    fetched_at: datetime = Field(
        ...,
        description="When the data was fetched/loaded"
    )
    
    data_version: str = Field(
        ...,
        description="Version identifier (e.g., '2024Q4', 'v1.0')"
    )
    
    sector_code: str = Field(
        ...,
        description="Sector code this benchmark applies to"
    )
    
    is_stale: bool = Field(
        default=False,
        description="Whether this data is considered stale"
    )
    
    staleness_days: Optional[int] = Field(
        None,
        ge=0,
        description="Days since data was considered fresh (if stale)"
    )
    
    @field_validator('fetched_at')
    @classmethod
    def validate_timestamp_tz_aware(cls, v: datetime) -> datetime:
        """Enforce timezone-aware timestamps normalized to UTC."""
        if v.tzinfo is None or v.utcoffset() is None:
            raise ValueError(
                "fetched_at must be timezone-aware. "
                "Use datetime.now(timezone.utc)"
            )
        return v.astimezone(timezone.utc)
    
    model_config = {"frozen": True}


# ============================================================================
# THRESHOLD MODELS
# ============================================================================

class RatioThresholds(BaseModel):
    """
    Percentile thresholds for a single financial ratio.
    
    Provides p50/p75/p90 percentiles plus derived thresholds
    (warning, critical) for scoring and alerting.
    
    Example:
        >>> rt = RatioThresholds(
        ...     ratio_key="debt_to_equity",
        ...     p50=0.8,
        ...     p75=1.2,
        ...     p90=2.0,
        ... )
        >>> rt.derived_thresholds
        {'warning': 1.2, 'critical': 2.0}
    """
    
    ratio_key: str = Field(
        ...,
        description="Ratio identifier (e.g., 'debt_to_equity', 'current_ratio')"
    )
    
    p50: float = Field(
        ...,
        description="50th percentile (median)"
    )
    
    p75: float = Field(
        ...,
        description="75th percentile"
    )
    
    p90: float = Field(
        ...,
        description="90th percentile"
    )
    
    sample_size: Optional[int] = Field(
        None,
        ge=1,
        description="Number of companies in sample (for confidence)"
    )
    
    @property
    def derived_thresholds(self) -> Dict[str, float]:
        """
        Derive warning/critical thresholds from percentiles.
        
        Default mapping:
        - warning: p75 (above 75% of industry)
        - critical: p90 (above 90% of industry)
        """
        return {
            "warning": self.p75,
            "critical": self.p90,
        }


class ThresholdProfile(BaseModel):
    """
    Complete threshold profile for a sector.
    
    Contains all ratio thresholds for a sector with full
    provenance and generation trace for audit.
    
    Example:
        >>> profile = ThresholdProfile(
        ...     sector_code="TECH",
        ...     ratios=[debt_ratio, current_ratio],
        ...     provenance=provenance,
        ...     generation_trace=["Loaded from file", "Computed p50/p75/p90"],
        ... )
    """
    
    sector_code: str = Field(
        ...,
        description="Sector code this profile applies to"
    )
    
    ratios: List[RatioThresholds] = Field(
        default_factory=list,
        description="List of ratio thresholds for this sector"
    )
    
    provenance: BenchmarkProvenance = Field(
        ...,
        description="Data provenance for audit trail"
    )
    
    generation_trace: List[str] = Field(
        default_factory=list,
        description="Auditable trace of generation steps"
    )
    
    def get_ratio(self, ratio_key: str) -> Optional[RatioThresholds]:
        """Get thresholds for a specific ratio by key."""
        for r in self.ratios:
            if r.ratio_key == ratio_key:
                return r
        return None
    
    def add_trace(self, step: str) -> None:
        """Add a step to the generation trace."""
        self.generation_trace.append(f"[{datetime.now(timezone.utc).isoformat()}] {step}")


# ============================================================================
# SECTOR BENCHMARK
# ============================================================================

class SectorBenchmark(BaseModel):
    """
    Raw sector benchmark data before threshold generation.
    
    Contains distribution data (medians, percentiles) for
    multiple ratios within a sector.
    
    Example:
        >>> sb = SectorBenchmark(
        ...     sector_code="TECH",
        ...     sector_name="Technology",
        ...     distributions={
        ...         "debt_to_equity": [0.5, 0.6, 0.8, 1.0, 1.2, 1.5],
        ...         "current_ratio": [1.2, 1.5, 1.8, 2.0, 2.5],
        ...     },
        ...     provenance=provenance,
        ... )
    """
    
    sector_code: str = Field(
        ...,
        description="Sector code identifier"
    )
    
    sector_name: str = Field(
        ...,
        description="Human-readable sector name"
    )
    
    distributions: Dict[str, List[float]] = Field(
        default_factory=dict,
        description="Ratio distributions {ratio_key: [values]}"
    )
    
    medians: Dict[str, float] = Field(
        default_factory=dict,
        description="Pre-computed median values {ratio_key: median}"
    )
    
    provenance: BenchmarkProvenance = Field(
        ...,
        description="Data provenance for audit"
    )
    
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata (source notes, etc.)"
    )


# ============================================================================
# FALLBACK RESULT
# ============================================================================

class BenchmarkFallbackResult(BaseModel):
    """
    Result of benchmark lookup with fallback information.
    
    Encapsulates the resolved threshold profile along with
    any fallback details, warnings, and staleness flags.
    
    Example:
        >>> result = resolver.resolve("UNKNOWN_SECTOR")
        >>> if result.fallback_type != FallbackType.NONE:
        ...     print(f"Fallback used: {result.fallback_reason}")
        >>> if result.staleness_flag:
        ...     print("WARNING: Using stale data")
    """
    
    profile: Optional[ThresholdProfile] = Field(
        None,
        description="Resolved threshold profile (None if completely unavailable)"
    )
    
    fallback_type: FallbackType = Field(
        default=FallbackType.NONE,
        description="Type of fallback applied"
    )
    
    fallback_reason: Optional[str] = Field(
        None,
        description="Human-readable explanation of fallback"
    )
    
    warnings: List[str] = Field(
        default_factory=list,
        description="List of warning messages"
    )
    
    staleness_flag: bool = Field(
        default=False,
        description="True if using stale/outdated data"
    )
    
    original_sector: str = Field(
        ...,
        description="Originally requested sector code"
    )
    
    resolved_sector: Optional[str] = Field(
        None,
        description="Sector actually used (if different from original)"
    )
    
    @property
    def is_fallback(self) -> bool:
        """True if any fallback was applied."""
        return self.fallback_type != FallbackType.NONE
    
    @property
    def requires_manual_review(self) -> bool:
        """True if staleness or critical fallback requires review."""
        return self.staleness_flag or self.fallback_type == FallbackType.CONSERVATIVE
    
    def add_warning(self, warning: str) -> None:
        """Add a warning message."""
        self.warnings.append(warning)
