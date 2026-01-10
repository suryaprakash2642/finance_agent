"""
Benchmarking Module (bb.v1)

EPIC 2: Sector-Aware Intelligence
Sprint 3: Benchmark Adapter + Threshold Profiles + Fallback Logic

This module provides industry-relative threshold profiles with:
- Benchmark data loading with full provenance tracking
- Percentile-based threshold generation (p50/p75/p90)
- Fallback chain: proxy sector → conservative defaults → last-known

LOCKED INTEGRATION:
- Follows blackboard envelope patterns from models.py
- Integrates with staleness.py for data freshness tracking
- Safety valve triggers for stale benchmark usage
"""

from .models import (
    # Enums
    BenchmarkSource,
    FallbackType,
    # Provenance
    BenchmarkProvenance,
    # Threshold data
    RatioThresholds,
    ThresholdProfile,
    # Fallback result
    BenchmarkFallbackResult,
    # Sector benchmark
    SectorBenchmark,
)

from .adapters import (
    BenchmarkAdapter,
    StaticV1Adapter,
    FileBenchmarkAdapter,
)

from .generator import (
    ThresholdProfileGenerator,
)

from .fallback import (
    FallbackResolver,
    PROXY_SECTOR_MAPPING,
)

__all__ = [
    # Enums
    "BenchmarkSource",
    "FallbackType",
    # Provenance
    "BenchmarkProvenance",
    # Threshold data
    "RatioThresholds",
    "ThresholdProfile",
    # Fallback result
    "BenchmarkFallbackResult",
    # Sector benchmark
    "SectorBenchmark",
    # Adapters
    "BenchmarkAdapter",
    "StaticV1Adapter",
    "FileBenchmarkAdapter",
    # Generator
    "ThresholdProfileGenerator",
    # Fallback
    "FallbackResolver",
    "PROXY_SECTOR_MAPPING",
]

__version__ = "benchmark.v1"
