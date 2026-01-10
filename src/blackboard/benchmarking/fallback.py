"""
Fallback Resolver (benchmark.v1)

EPIC 2: Sector-Aware Intelligence
Story 2.3: Fallback Logic (Proxy/Conservative/Last-known)

This module handles missing benchmarks with a fallback chain:
1. Primary sector lookup
2. Proxy sector (related industry)
3. Conservative defaults (safe thresholds)
4. Last-known with staleness flag

LOCKED RULES:
- Every fallback must generate explicit warning
- Staleness flag always set for last-known
- Manual review triggered for conservative fallback
"""

from datetime import datetime, timezone
from typing import Dict, List, Optional

from .models import (
    BenchmarkSource,
    BenchmarkProvenance,
    FallbackType,
    RatioThresholds,
    ThresholdProfile,
    SectorBenchmark,
    BenchmarkFallbackResult,
)
from .adapters import BenchmarkAdapter
from .generator import ThresholdProfileGenerator


# ============================================================================
# PROXY SECTOR MAPPING
# ============================================================================

PROXY_SECTOR_MAPPING: Dict[str, List[str]] = {
    # Technology proxies
    "SOFTWARE": ["TECH", "INDUSTRIAL"],
    "HARDWARE": ["TECH", "INDUSTRIAL"],
    "SEMICONDUCTOR": ["TECH", "INDUSTRIAL"],
    "IT_SERVICES": ["TECH", "FINANCE"],
    
    # Financial sector proxies
    "BANKING": ["FINANCE"],
    "INSURANCE": ["FINANCE"],
    "ASSET_MANAGEMENT": ["FINANCE"],
    "FINTECH": ["TECH", "FINANCE"],
    
    # Healthcare proxies
    "PHARMA": ["HEALTHCARE"],
    "BIOTECH": ["HEALTHCARE", "TECH"],
    "MEDICAL_DEVICES": ["HEALTHCARE", "INDUSTRIAL"],
    "HEALTHCARE_SERVICES": ["HEALTHCARE"],
    
    # Consumer proxies
    "RETAIL": ["CONSUMER"],
    "FMCG": ["CONSUMER"],
    "APPAREL": ["CONSUMER", "INDUSTRIAL"],
    "FOOD_BEVERAGE": ["CONSUMER"],
    
    # Industrial proxies
    "MANUFACTURING": ["INDUSTRIAL"],
    "AEROSPACE": ["INDUSTRIAL", "TECH"],
    "AUTOMOTIVE": ["INDUSTRIAL", "CONSUMER"],
    "CONSTRUCTION": ["INDUSTRIAL", "MATERIALS"],
    
    # Energy proxies
    "OIL_GAS": ["ENERGY"],
    "RENEWABLE": ["ENERGY", "UTILITIES"],
    "MINING": ["ENERGY", "MATERIALS"],
    
    # Other proxies
    "TELECOM": ["TECH", "UTILITIES"],
    "MEDIA": ["CONSUMER", "TECH"],
    "REAL_ESTATE": ["FINANCE", "UTILITIES"],
}


# ============================================================================
# CONSERVATIVE DEFAULT THRESHOLDS
# ============================================================================

CONSERVATIVE_DEFAULTS: Dict[str, Dict[str, float]] = {
    # Leverage ratios - conservative = assume higher risk
    "debt_to_equity": {"p50": 1.0, "p75": 1.5, "p90": 2.0},
    "debt_to_assets": {"p50": 0.45, "p75": 0.55, "p90": 0.65},
    
    # Liquidity ratios - conservative = lower thresholds
    "current_ratio": {"p50": 1.5, "p75": 1.2, "p90": 1.0},
    "quick_ratio": {"p50": 1.0, "p75": 0.8, "p90": 0.6},
    
    # Coverage ratios - conservative = lower coverage acceptable
    "interest_coverage": {"p50": 5.0, "p75": 3.0, "p90": 2.0},
    
    # Profitability - conservative = lower expectations
    "operating_margin": {"p50": 0.10, "p75": 0.05, "p90": 0.02},
    "return_on_equity": {"p50": 0.10, "p75": 0.05, "p90": 0.02},
}


# ============================================================================
# FALLBACK RESOLVER
# ============================================================================

class FallbackResolver:
    """
    Resolve benchmarks with fallback chain for missing data.
    
    Implements the fallback chain:
    1. Primary sector → Direct lookup
    2. Proxy sector → Related industry mapping
    3. Conservative → Safe default thresholds
    4. Last-known → Cached data with staleness warning
    
    Example:
        >>> resolver = FallbackResolver(adapters=[static_adapter])
        >>> result = resolver.resolve("UNKNOWN_SECTOR")
        >>> print(result.fallback_type)
        FallbackType.CONSERVATIVE
        >>> print(result.warnings)
        ['Sector UNKNOWN_SECTOR not found, using conservative defaults']
    """
    
    def __init__(
        self,
        adapters: List[BenchmarkAdapter],
        proxy_mapping: Optional[Dict[str, List[str]]] = None,
        conservative_defaults: Optional[Dict[str, Dict[str, float]]] = None,
        staleness_threshold_days: int = 90,
        last_known_cache: Optional[Dict[str, ThresholdProfile]] = None,
    ):
        """
        Initialize resolver with fallback chain components.
        
        Args:
            adapters: List of benchmark adapters to try in order
            proxy_mapping: Sector -> proxy sectors mapping
            conservative_defaults: Conservative ratio thresholds
            staleness_threshold_days: Days after which data is stale
            last_known_cache: Cache of last-known profiles
        """
        self._adapters = adapters
        self._proxy_mapping = proxy_mapping or PROXY_SECTOR_MAPPING
        self._conservative = conservative_defaults or CONSERVATIVE_DEFAULTS
        self._staleness_days = staleness_threshold_days
        self._last_known: Dict[str, ThresholdProfile] = last_known_cache or {}
        self._generator = ThresholdProfileGenerator()
    
    def resolve(self, sector_code: str) -> BenchmarkFallbackResult:
        """
        Resolve benchmark for a sector with fallback chain.
        
        Applies fallback chain in order:
        1. Try primary sector in all adapters
        2. Try proxy sectors if mapped
        3. Use conservative defaults
        4. Check last-known cache with staleness
        
        Args:
            sector_code: Sector code to resolve
            
        Returns:
            BenchmarkFallbackResult with profile and fallback info
        """
        normalized_code = sector_code.upper()
        warnings: List[str] = []
        
        # Step 1: Try primary sector lookup
        profile = self._try_primary_lookup(normalized_code, warnings)
        if profile:
            return BenchmarkFallbackResult(
                profile=profile,
                fallback_type=FallbackType.NONE,
                original_sector=normalized_code,
                resolved_sector=normalized_code,
                warnings=warnings,
            )
        
        # Step 2: Try proxy sector
        proxy_profile, proxy_sector = self._try_proxy_lookup(normalized_code, warnings)
        if proxy_profile:
            return BenchmarkFallbackResult(
                profile=proxy_profile,
                fallback_type=FallbackType.PROXY_SECTOR,
                fallback_reason=f"Using proxy sector {proxy_sector} for {normalized_code}",
                original_sector=normalized_code,
                resolved_sector=proxy_sector,
                warnings=warnings,
            )
        
        # Step 3: Check last-known cache
        last_known = self._try_last_known(normalized_code, warnings)
        if last_known:
            return BenchmarkFallbackResult(
                profile=last_known,
                fallback_type=FallbackType.LAST_KNOWN,
                fallback_reason=f"Using cached data for {normalized_code} (may be stale)",
                original_sector=normalized_code,
                resolved_sector=normalized_code,
                staleness_flag=True,
                warnings=warnings,
            )
        
        # Step 4: Use conservative defaults
        conservative = self._build_conservative_profile(normalized_code, warnings)
        return BenchmarkFallbackResult(
            profile=conservative,
            fallback_type=FallbackType.CONSERVATIVE,
            fallback_reason=f"No benchmark data for {normalized_code}, using conservative defaults",
            original_sector=normalized_code,
            resolved_sector=None,
            staleness_flag=False,
            warnings=warnings,
        )
    
    def _try_primary_lookup(
        self,
        sector_code: str,
        warnings: List[str],
    ) -> Optional[ThresholdProfile]:
        """Try to load benchmark from primary sector."""
        for adapter in self._adapters:
            benchmark = adapter.load(sector_code)
            if benchmark:
                profile = self._generator.generate_from_benchmark(benchmark)
                # Cache for future last-known lookup
                self._last_known[sector_code] = profile
                return profile
        
        warnings.append(f"Primary lookup failed: sector {sector_code} not found in any adapter")
        return None
    
    def _try_proxy_lookup(
        self,
        sector_code: str,
        warnings: List[str],
    ) -> tuple[Optional[ThresholdProfile], Optional[str]]:
        """Try to load benchmark from proxy sectors."""
        proxy_sectors = self._proxy_mapping.get(sector_code, [])
        
        if not proxy_sectors:
            return None, None
        
        for proxy in proxy_sectors:
            for adapter in self._adapters:
                benchmark = adapter.load(proxy)
                if benchmark:
                    profile = self._generator.generate_from_benchmark(benchmark)
                    warnings.append(
                        f"WARNING: Using proxy sector {proxy} for {sector_code}"
                    )
                    return profile, proxy
        
        warnings.append(f"Proxy lookup failed: tried {proxy_sectors}")
        return None, None
    
    def _try_last_known(
        self,
        sector_code: str,
        warnings: List[str],
    ) -> Optional[ThresholdProfile]:
        """Check last-known cache for stale data."""
        if sector_code not in self._last_known:
            return None
        
        profile = self._last_known[sector_code]
        
        # Check staleness
        age_days = (datetime.now(timezone.utc) - profile.provenance.fetched_at).days
        if age_days > self._staleness_days:
            warnings.append(
                f"STALENESS WARNING: Using {age_days}-day old data for {sector_code} "
                f"(threshold: {self._staleness_days} days)"
            )
        else:
            warnings.append(
                f"Using cached data for {sector_code} (age: {age_days} days)"
            )
        
        return profile
    
    def _build_conservative_profile(
        self,
        sector_code: str,
        warnings: List[str],
    ) -> ThresholdProfile:
        """Build profile from conservative defaults."""
        warnings.append(
            f"CONSERVATIVE FALLBACK: No data available for {sector_code}. "
            f"Using conservative industry-agnostic defaults. "
            f"MANUAL REVIEW RECOMMENDED."
        )
        
        ratios: List[RatioThresholds] = []
        for ratio_key, thresholds in sorted(self._conservative.items()):
            ratios.append(RatioThresholds(
                ratio_key=ratio_key,
                p50=thresholds["p50"],
                p75=thresholds["p75"],
                p90=thresholds["p90"],
                sample_size=None,
            ))
        
        provenance = BenchmarkProvenance(
            source=BenchmarkSource.STATIC_V1,
            source_id="conservative_defaults",
            fetched_at=datetime.now(timezone.utc),
            data_version="conservative.v1",
            sector_code="GENERIC",
            is_stale=False,
        )
        
        return ThresholdProfile(
            sector_code="GENERIC",
            ratios=ratios,
            provenance=provenance,
            generation_trace=[
                f"[{datetime.now(timezone.utc).isoformat()}] Using conservative fallback for {sector_code}",
                f"[{datetime.now(timezone.utc).isoformat()}] Loaded {len(ratios)} conservative ratio thresholds",
            ],
        )
    
    def update_cache(self, sector_code: str, profile: ThresholdProfile) -> None:
        """Manually update the last-known cache."""
        self._last_known[sector_code.upper()] = profile
    
    def clear_cache(self, sector_code: Optional[str] = None) -> None:
        """Clear last-known cache (all or specific sector)."""
        if sector_code:
            self._last_known.pop(sector_code.upper(), None)
        else:
            self._last_known.clear()
    
    @property
    def cached_sectors(self) -> List[str]:
        """List sectors in last-known cache."""
        return list(self._last_known.keys())
