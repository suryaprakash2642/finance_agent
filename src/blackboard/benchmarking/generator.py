"""
Threshold Profile Generator (benchmark.v1)

EPIC 2: Sector-Aware Intelligence
Story 2.2: Threshold Profile Generator

This module generates percentile-based threshold profiles
(p50/p75/p90) from sector distribution data with auditable trace.

LOCKED RULES:
- Every generation step must be traced
- Percentiles calculated from distribution data or medians
- Derived thresholds (warning/critical) auto-computed
"""

import statistics
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .models import (
    BenchmarkProvenance,
    RatioThresholds,
    ThresholdProfile,
    SectorBenchmark,
)


# ============================================================================
# THRESHOLD PROFILE GENERATOR
# ============================================================================

class ThresholdProfileGenerator:
    """
    Generate p50/p75/p90 threshold profiles from sector benchmarks.
    
    Produces auditable threshold profiles with complete generation
    trace for compliance and debugging.
    
    Example:
        >>> generator = ThresholdProfileGenerator()
        >>> profile = generator.generate_from_benchmark(sector_benchmark)
        >>> print(profile.generation_trace)
        ['[2024-01-05T12:00:00] Started generation for TECH',
         '[2024-01-05T12:00:00] Computed percentiles for debt_to_equity',
         ...]
    """
    
    def __init__(
        self,
        warning_percentile: float = 0.75,
        critical_percentile: float = 0.90,
    ):
        """
        Initialize generator with threshold percentile mappings.
        
        Args:
            warning_percentile: Percentile for warning threshold
            critical_percentile: Percentile for critical threshold
        """
        self._warning_pct = warning_percentile
        self._critical_pct = critical_percentile
    
    def generate_from_benchmark(
        self,
        benchmark: SectorBenchmark,
    ) -> ThresholdProfile:
        """
        Generate threshold profile from a sector benchmark.
        
        Uses distributions if available, otherwise estimates from medians.
        
        Args:
            benchmark: Sector benchmark with distribution data
            
        Returns:
            ThresholdProfile with p50/p75/p90 for all available ratios
        """
        trace: List[str] = []
        ratios: List[RatioThresholds] = []
        
        self._add_trace(trace, f"Started generation for {benchmark.sector_code}")
        self._add_trace(trace, f"Source: {benchmark.provenance.source.value}")
        
        # Process all available ratios
        all_ratio_keys = set(benchmark.distributions.keys()) | set(benchmark.medians.keys())
        
        for ratio_key in sorted(all_ratio_keys):
            distribution = benchmark.distributions.get(ratio_key, [])
            median = benchmark.medians.get(ratio_key)
            
            if distribution:
                # Calculate percentiles from distribution
                ratio_threshold = self._compute_from_distribution(
                    ratio_key, distribution, trace
                )
            elif median is not None:
                # Estimate percentiles from median
                ratio_threshold = self._estimate_from_median(
                    ratio_key, median, trace
                )
            else:
                self._add_trace(trace, f"Skipped {ratio_key}: no data available")
                continue
            
            if ratio_threshold:
                ratios.append(ratio_threshold)
        
        self._add_trace(trace, f"Generated {len(ratios)} ratio thresholds")
        
        return ThresholdProfile(
            sector_code=benchmark.sector_code,
            ratios=ratios,
            provenance=benchmark.provenance,
            generation_trace=trace,
        )
    
    def generate_from_distributions(
        self,
        sector_code: str,
        distributions: Dict[str, List[float]],
        provenance: BenchmarkProvenance,
    ) -> ThresholdProfile:
        """
        Generate threshold profile from raw distribution data.
        
        Args:
            sector_code: Sector identifier
            distributions: Dict mapping ratio keys to value lists
            provenance: Provenance for the source data
            
        Returns:
            ThresholdProfile with computed percentiles
        """
        trace: List[str] = []
        ratios: List[RatioThresholds] = []
        
        self._add_trace(trace, f"Started generation for {sector_code} from raw distributions")
        
        for ratio_key, values in sorted(distributions.items()):
            ratio_threshold = self._compute_from_distribution(ratio_key, values, trace)
            if ratio_threshold:
                ratios.append(ratio_threshold)
        
        self._add_trace(trace, f"Generated {len(ratios)} ratio thresholds")
        
        return ThresholdProfile(
            sector_code=sector_code,
            ratios=ratios,
            provenance=provenance,
            generation_trace=trace,
        )
    
    def _compute_from_distribution(
        self,
        ratio_key: str,
        values: List[float],
        trace: List[str],
    ) -> Optional[RatioThresholds]:
        """Compute percentiles from distribution values."""
        if not values:
            self._add_trace(trace, f"Skipped {ratio_key}: empty distribution")
            return None
        
        if len(values) < 3:
            self._add_trace(
                trace,
                f"Warning: {ratio_key} has only {len(values)} data points"
            )
        
        sorted_values = sorted(values)
        n = len(sorted_values)
        
        # Calculate percentiles
        p50 = self._percentile(sorted_values, 0.50)
        p75 = self._percentile(sorted_values, 0.75)
        p90 = self._percentile(sorted_values, 0.90)
        
        self._add_trace(
            trace,
            f"Computed {ratio_key}: p50={p50:.4f}, p75={p75:.4f}, p90={p90:.4f} (n={n})"
        )
        
        return RatioThresholds(
            ratio_key=ratio_key,
            p50=p50,
            p75=p75,
            p90=p90,
            sample_size=n,
        )
    
    def _estimate_from_median(
        self,
        ratio_key: str,
        median: float,
        trace: List[str],
    ) -> RatioThresholds:
        """
        Estimate percentiles from median using standard multipliers.
        
        When only median is available, estimate higher percentiles
        using industry-standard multipliers:
        - p75 ≈ median × 1.3
        - p90 ≈ median × 1.7
        
        These are conservative estimates based on typical financial
        ratio distributions (log-normal).
        """
        p50 = median
        p75 = median * 1.3  # Conservative estimate
        p90 = median * 1.7  # Conservative estimate
        
        self._add_trace(
            trace,
            f"Estimated {ratio_key} from median={median:.4f}: "
            f"p75={p75:.4f}, p90={p90:.4f} (estimated × 1.3/1.7)"
        )
        
        return RatioThresholds(
            ratio_key=ratio_key,
            p50=p50,
            p75=p75,
            p90=p90,
            sample_size=None,  # Unknown when estimated
        )
    
    def _percentile(self, sorted_values: List[float], pct: float) -> float:
        """
        Calculate percentile from sorted values.
        
        Uses linear interpolation between nearest ranks.
        """
        if not sorted_values:
            return 0.0
        
        n = len(sorted_values)
        if n == 1:
            return sorted_values[0]
        
        # Calculate index
        idx = pct * (n - 1)
        lower_idx = int(idx)
        upper_idx = min(lower_idx + 1, n - 1)
        
        # Interpolate
        weight = idx - lower_idx
        return sorted_values[lower_idx] * (1 - weight) + sorted_values[upper_idx] * weight
    
    def _add_trace(self, trace: List[str], message: str) -> None:
        """Add timestamped message to trace."""
        timestamp = datetime.now(timezone.utc).isoformat()
        trace.append(f"[{timestamp}] {message}")
    
    def derive_thresholds(
        self,
        ratio: RatioThresholds,
        warning_pct: Optional[float] = None,
        critical_pct: Optional[float] = None,
    ) -> Dict[str, float]:
        """
        Derive warning/critical thresholds from ratio percentiles.
        
        Args:
            ratio: RatioThresholds to derive from
            warning_pct: Override warning percentile (0.75 default)
            critical_pct: Override critical percentile (0.90 default)
            
        Returns:
            Dict with 'warning' and 'critical' threshold values
        """
        # Use specified or default percentiles
        w_pct = warning_pct or self._warning_pct
        c_pct = critical_pct or self._critical_pct
        
        # Map percentiles to threshold values
        if w_pct == 0.75:
            warning = ratio.p75
        elif w_pct == 0.50:
            warning = ratio.p50
        else:
            # Interpolate
            warning = ratio.p50 + (ratio.p75 - ratio.p50) * (w_pct - 0.50) / 0.25
        
        if c_pct == 0.90:
            critical = ratio.p90
        elif c_pct == 0.75:
            critical = ratio.p75
        else:
            # Interpolate between p75 and p90
            critical = ratio.p75 + (ratio.p90 - ratio.p75) * (c_pct - 0.75) / 0.15
        
        return {
            "warning": round(warning, 4),
            "critical": round(critical, 4),
        }
