"""
Tests for EPIC 2: Sector-Aware Intelligence (Benchmarking)

Comprehensive tests covering:
- Story 2.1: Benchmark Adapter (Data + Provenance)
- Story 2.2: Threshold Profile Generator  
- Story 2.3: Fallback Logic (Proxy/Conservative/Last-known)
"""

import pytest
import json
import tempfile
from datetime import datetime, timezone, timedelta
from pathlib import Path

from src.blackboard.benchmarking import (
    # Enums
    BenchmarkSource,
    FallbackType,
    # Models
    BenchmarkProvenance,
    RatioThresholds,
    ThresholdProfile,
    SectorBenchmark,
    BenchmarkFallbackResult,
    # Adapters
    StaticV1Adapter,
    FileBenchmarkAdapter,
    # Generator
    ThresholdProfileGenerator,
    # Fallback
    FallbackResolver,
    PROXY_SECTOR_MAPPING,
)


# ============================================================================
# TEST FIXTURES
# ============================================================================

@pytest.fixture
def static_adapter():
    """Create a StaticV1Adapter instance."""
    return StaticV1Adapter()


@pytest.fixture
def sample_provenance():
    """Create a sample provenance object."""
    return BenchmarkProvenance(
        source=BenchmarkSource.STATIC_V1,
        source_id="test",
        fetched_at=datetime.now(timezone.utc),
        data_version="test.v1",
        sector_code="TECH",
    )


@pytest.fixture
def sample_benchmark(sample_provenance):
    """Create a sample sector benchmark."""
    return SectorBenchmark(
        sector_code="TECH",
        sector_name="Technology",
        distributions={
            "debt_to_equity": [0.1, 0.3, 0.5, 0.7, 0.9, 1.2, 1.5],
            "current_ratio": [1.0, 1.5, 2.0, 2.5, 3.0],
        },
        medians={
            "debt_to_equity": 0.5,
            "current_ratio": 2.0,
        },
        provenance=sample_provenance,
    )


@pytest.fixture
def temp_csv_file():
    """Create a temporary CSV benchmark file."""
    content = """sector_code,sector_name,ratio_key,p50,p75,p90
CUSTOM,Custom Sector,debt_to_equity,0.6,0.9,1.3
CUSTOM,Custom Sector,current_ratio,1.8,1.5,1.2
"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        f.write(content)
        return f.name


@pytest.fixture
def temp_json_file():
    """Create a temporary JSON benchmark file."""
    data = {
        "version": "test.2024Q4",
        "sectors": {
            "JSON_SECTOR": {
                "sector_name": "JSON Test Sector",
                "medians": {
                    "debt_to_equity": 0.55,
                    "operating_margin": 0.12,
                },
                "distributions": {
                    "debt_to_equity": [0.2, 0.4, 0.55, 0.7, 0.9],
                }
            }
        }
    }
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        json.dump(data, f)
        return f.name


# ============================================================================
# STORY 2.1: BENCHMARK ADAPTER TESTS
# ============================================================================

class TestBenchmarkProvenance:
    """Tests for BenchmarkProvenance model."""
    
    def test_provenance_creation(self):
        """Provenance should be created with all required fields."""
        prov = BenchmarkProvenance(
            source=BenchmarkSource.FILE_FEED,
            source_id="test.csv",
            fetched_at=datetime.now(timezone.utc),
            data_version="2024Q4",
            sector_code="TECH",
        )
        
        assert prov.source == BenchmarkSource.FILE_FEED
        assert prov.source_id == "test.csv"
        assert prov.is_stale == False
    
    def test_provenance_requires_tz_aware_timestamp(self):
        """Provenance should reject naive datetime."""
        with pytest.raises(ValueError, match="timezone-aware"):
            BenchmarkProvenance(
                source=BenchmarkSource.STATIC_V1,
                source_id="test",
                fetched_at=datetime.now(),  # Naive datetime
                data_version="v1",
                sector_code="TECH",
            )
    
    def test_provenance_is_frozen(self, sample_provenance):
        """Provenance should be immutable."""
        with pytest.raises(Exception):  # ValidationError for frozen model
            sample_provenance.source = BenchmarkSource.API


class TestStaticV1Adapter:
    """Tests for StaticV1Adapter."""
    
    def test_load_known_sector(self, static_adapter):
        """Loading a known sector should return benchmark data."""
        benchmark = static_adapter.load("TECH")
        
        assert benchmark is not None
        assert benchmark.sector_code == "TECH"
        assert benchmark.sector_name == "Technology"
        assert "debt_to_equity" in benchmark.medians
    
    def test_load_unknown_sector_returns_none(self, static_adapter):
        """Loading unknown sector should return None."""
        benchmark = static_adapter.load("UNKNOWN_SECTOR_XYZ")
        
        assert benchmark is None
    
    def test_load_case_insensitive(self, static_adapter):
        """Sector lookup should be case-insensitive."""
        benchmark1 = static_adapter.load("tech")
        benchmark2 = static_adapter.load("TECH")
        benchmark3 = static_adapter.load("Tech")
        
        assert benchmark1 is not None
        assert benchmark2 is not None
        assert benchmark3 is not None
        assert benchmark1.sector_code == benchmark2.sector_code
    
    def test_provenance_recorded(self, static_adapter):
        """Adapter should record complete provenance."""
        benchmark = static_adapter.load("FINANCE")
        
        assert benchmark.provenance.source == BenchmarkSource.STATIC_V1
        assert benchmark.provenance.source_id == "static_v1_benchmarks"
        assert benchmark.provenance.sector_code == "FINANCE"
        assert benchmark.provenance.is_stale == False
    
    def test_list_sectors(self, static_adapter):
        """Should list all available sectors."""
        sectors = static_adapter.list_sectors()
        
        assert "TECH" in sectors
        assert "FINANCE" in sectors
        assert "HEALTHCARE" in sectors
        assert len(sectors) >= 5
    
    def test_distributions_available(self, static_adapter):
        """Static adapter should provide distribution data."""
        benchmark = static_adapter.load("TECH")
        
        assert benchmark.distributions is not None
        assert "debt_to_equity" in benchmark.distributions
        assert len(benchmark.distributions["debt_to_equity"]) > 3


class TestFileBenchmarkAdapter:
    """Tests for FileBenchmarkAdapter."""
    
    def test_load_csv_file(self, temp_csv_file):
        """Should load benchmarks from CSV file."""
        adapter = FileBenchmarkAdapter(temp_csv_file, format="csv")
        benchmark = adapter.load("CUSTOM")
        
        assert benchmark is not None
        assert benchmark.sector_code == "CUSTOM"
        assert benchmark.medians["debt_to_equity"] == 0.6
    
    def test_load_json_file(self, temp_json_file):
        """Should load benchmarks from JSON file."""
        adapter = FileBenchmarkAdapter(temp_json_file, format="json")
        benchmark = adapter.load("JSON_SECTOR")
        
        assert benchmark is not None
        assert benchmark.sector_name == "JSON Test Sector"
        assert benchmark.medians["operating_margin"] == 0.12
    
    def test_file_not_found_returns_none(self):
        """Missing file should return None on load."""
        adapter = FileBenchmarkAdapter("/nonexistent/path.csv")
        benchmark = adapter.load("ANY")
        
        assert benchmark is None
    
    def test_provenance_includes_file_path(self, temp_csv_file):
        """Provenance should include source file path."""
        adapter = FileBenchmarkAdapter(temp_csv_file)
        benchmark = adapter.load("CUSTOM")
        
        assert benchmark.provenance.source == BenchmarkSource.FILE_FEED
        assert temp_csv_file in benchmark.provenance.source_id
    
    def test_invalid_format_raises_error(self):
        """Invalid format should raise ValueError."""
        with pytest.raises(ValueError, match="Unsupported format"):
            FileBenchmarkAdapter("file.txt", format="xml")


# ============================================================================
# STORY 2.2: THRESHOLD PROFILE GENERATOR TESTS
# ============================================================================

class TestRatioThresholds:
    """Tests for RatioThresholds model."""
    
    def test_derived_thresholds(self):
        """Derived thresholds should map p75/p90 to warning/critical."""
        ratio = RatioThresholds(
            ratio_key="debt_to_equity",
            p50=0.5,
            p75=0.8,
            p90=1.2,
        )
        
        derived = ratio.derived_thresholds
        
        assert derived["warning"] == 0.8
        assert derived["critical"] == 1.2
    
    def test_sample_size_optional(self):
        """Sample size should be optional."""
        ratio = RatioThresholds(
            ratio_key="test",
            p50=1.0,
            p75=1.5,
            p90=2.0,
        )
        
        assert ratio.sample_size is None


class TestThresholdProfile:
    """Tests for ThresholdProfile model."""
    
    def test_get_ratio_by_key(self, sample_provenance):
        """Should retrieve ratio by key."""
        profile = ThresholdProfile(
            sector_code="TECH",
            ratios=[
                RatioThresholds(ratio_key="debt_to_equity", p50=0.5, p75=0.8, p90=1.2),
                RatioThresholds(ratio_key="current_ratio", p50=2.0, p75=1.5, p90=1.2),
            ],
            provenance=sample_provenance,
        )
        
        debt = profile.get_ratio("debt_to_equity")
        assert debt is not None
        assert debt.p50 == 0.5
        
        unknown = profile.get_ratio("unknown_ratio")
        assert unknown is None
    
    def test_add_trace(self, sample_provenance):
        """Should add timestamped trace entries."""
        profile = ThresholdProfile(
            sector_code="TEST",
            ratios=[],
            provenance=sample_provenance,
        )
        
        profile.add_trace("Test step 1")
        profile.add_trace("Test step 2")
        
        assert len(profile.generation_trace) == 2
        assert "Test step 1" in profile.generation_trace[0]


class TestThresholdProfileGenerator:
    """Tests for ThresholdProfileGenerator."""
    
    def test_generate_from_benchmark(self, sample_benchmark):
        """Should generate profile from sector benchmark."""
        generator = ThresholdProfileGenerator()
        profile = generator.generate_from_benchmark(sample_benchmark)
        
        assert profile.sector_code == "TECH"
        assert len(profile.ratios) >= 2
    
    def test_percentile_calculation(self):
        """Should calculate correct percentiles."""
        generator = ThresholdProfileGenerator()
        
        # Test data: [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
        values = list(range(10, 110, 10))
        
        profile = generator.generate_from_distributions(
            sector_code="TEST",
            distributions={"test_ratio": values},
            provenance=BenchmarkProvenance(
                source=BenchmarkSource.STATIC_V1,
                source_id="test",
                fetched_at=datetime.now(timezone.utc),
                data_version="v1",
                sector_code="TEST",
            ),
        )
        
        ratio = profile.get_ratio("test_ratio")
        assert ratio is not None
        assert ratio.p50 == pytest.approx(55.0, abs=1)  # Median
        assert ratio.p90 > ratio.p75 > ratio.p50
    
    def test_generation_trace_recorded(self, sample_benchmark):
        """Should record all generation steps in trace."""
        generator = ThresholdProfileGenerator()
        profile = generator.generate_from_benchmark(sample_benchmark)
        
        assert len(profile.generation_trace) > 0
        assert any("Started generation" in t for t in profile.generation_trace)
        assert any("debt_to_equity" in t for t in profile.generation_trace)
    
    def test_estimate_from_median_only(self, sample_provenance):
        """Should estimate percentiles when only median available."""
        benchmark = SectorBenchmark(
            sector_code="MEDIAN_ONLY",
            sector_name="Median Only Sector",
            distributions={},
            medians={"simple_ratio": 1.0},
            provenance=sample_provenance,
        )
        
        generator = ThresholdProfileGenerator()
        profile = generator.generate_from_benchmark(benchmark)
        
        ratio = profile.get_ratio("simple_ratio")
        assert ratio is not None
        assert ratio.p50 == 1.0
        assert ratio.p75 == pytest.approx(1.3, abs=0.01)  # 1.0 * 1.3
        assert ratio.p90 == pytest.approx(1.7, abs=0.01)  # 1.0 * 1.7


# ============================================================================
# STORY 2.3: FALLBACK LOGIC TESTS
# ============================================================================

class TestBenchmarkFallbackResult:
    """Tests for BenchmarkFallbackResult model."""
    
    def test_is_fallback_property(self):
        """is_fallback should return True when fallback applied."""
        result_direct = BenchmarkFallbackResult(
            fallback_type=FallbackType.NONE,
            original_sector="TECH",
        )
        assert not result_direct.is_fallback
        
        result_proxy = BenchmarkFallbackResult(
            fallback_type=FallbackType.PROXY_SECTOR,
            original_sector="SOFTWARE",
        )
        assert result_proxy.is_fallback
    
    def test_requires_manual_review(self):
        """Manual review required for conservative fallback or staleness."""
        result_ok = BenchmarkFallbackResult(
            fallback_type=FallbackType.NONE,
            original_sector="TECH",
        )
        assert not result_ok.requires_manual_review
        
        result_conservative = BenchmarkFallbackResult(
            fallback_type=FallbackType.CONSERVATIVE,
            original_sector="UNKNOWN",
        )
        assert result_conservative.requires_manual_review
        
        result_stale = BenchmarkFallbackResult(
            fallback_type=FallbackType.LAST_KNOWN,
            original_sector="TECH",
            staleness_flag=True,
        )
        assert result_stale.requires_manual_review


class TestFallbackResolver:
    """Tests for FallbackResolver."""
    
    def test_direct_lookup_success(self, static_adapter):
        """Direct lookup should succeed for known sectors."""
        resolver = FallbackResolver(adapters=[static_adapter])
        result = resolver.resolve("TECH")
        
        assert result.fallback_type == FallbackType.NONE
        assert result.profile is not None
        assert result.original_sector == "TECH"
        assert result.resolved_sector == "TECH"
    
    def test_proxy_sector_fallback(self, static_adapter):
        """Should fall back to proxy sector when primary not found."""
        resolver = FallbackResolver(adapters=[static_adapter])
        result = resolver.resolve("SOFTWARE")  # Maps to TECH
        
        assert result.fallback_type == FallbackType.PROXY_SECTOR
        assert result.profile is not None
        assert result.original_sector == "SOFTWARE"
        assert result.resolved_sector == "TECH"
        assert any("proxy" in w.lower() for w in result.warnings)
    
    def test_conservative_fallback(self, static_adapter):
        """Should fall back to conservative defaults when nothing found."""
        resolver = FallbackResolver(
            adapters=[static_adapter],
            proxy_mapping={},  # Empty proxy mapping
        )
        result = resolver.resolve("COMPLETELY_UNKNOWN_SECTOR")
        
        assert result.fallback_type == FallbackType.CONSERVATIVE
        assert result.profile is not None
        assert result.profile.sector_code == "GENERIC"
        assert any("CONSERVATIVE" in w for w in result.warnings)
    
    def test_last_known_with_staleness(self, static_adapter, sample_provenance):
        """Should use last-known cache with staleness warning."""
        # Pre-populate cache
        old_profile = ThresholdProfile(
            sector_code="CACHED_SECTOR",
            ratios=[],
            provenance=sample_provenance,
        )
        
        resolver = FallbackResolver(
            adapters=[static_adapter],
            proxy_mapping={},
            last_known_cache={"CACHED_SECTOR": old_profile},
        )
        result = resolver.resolve("CACHED_SECTOR")
        
        assert result.fallback_type == FallbackType.LAST_KNOWN
        assert result.staleness_flag == True
    
    def test_warnings_explicit(self, static_adapter):
        """All fallbacks should generate explicit warnings."""
        resolver = FallbackResolver(adapters=[static_adapter])
        
        # Unknown sector should generate warnings
        result = resolver.resolve("TOTALLY_UNKNOWN")
        
        assert len(result.warnings) > 0
    
    def test_cache_management(self, static_adapter):
        """Should manage last-known cache properly."""
        resolver = FallbackResolver(adapters=[static_adapter])
        
        # Load a sector (populates cache)
        resolver.resolve("TECH")
        
        assert "TECH" in resolver.cached_sectors
        
        # Clear specific sector
        resolver.clear_cache("TECH")
        assert "TECH" not in resolver.cached_sectors
    
    def test_proxy_mapping_structure(self):
        """Default proxy mapping should have expected structure."""
        assert "SOFTWARE" in PROXY_SECTOR_MAPPING
        assert "TECH" in PROXY_SECTOR_MAPPING["SOFTWARE"]


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestBenchmarkingIntegration:
    """End-to-end integration tests."""
    
    def test_full_pipeline(self, static_adapter):
        """Test complete benchmark resolution pipeline."""
        resolver = FallbackResolver(adapters=[static_adapter])
        
        # Known sector
        result = resolver.resolve("HEALTHCARE")
        assert result.profile is not None
        assert result.profile.sector_code == "HEALTHCARE"
        
        # Get specific threshold
        debt_ratio = result.profile.get_ratio("debt_to_equity")
        assert debt_ratio is not None
        assert debt_ratio.p50 > 0
    
    def test_import_from_blackboard(self):
        """Should be importable from main blackboard module."""
        from src.blackboard import (
            BenchmarkSource,
            FallbackType,
            BenchmarkProvenance,
            ThresholdProfile,
            StaticV1Adapter,
            FallbackResolver,
        )
        
        adapter = StaticV1Adapter()
        resolver = FallbackResolver(adapters=[adapter])
        result = resolver.resolve("TECH")
        
        assert result.profile is not None


# ============================================================================
# EDGE CASES
# ============================================================================

class TestEdgeCases:
    """Edge case and boundary tests."""
    
    def test_empty_distribution(self, sample_provenance):
        """Should handle empty distribution gracefully."""
        benchmark = SectorBenchmark(
            sector_code="EMPTY",
            sector_name="Empty Sector",
            distributions={"empty_ratio": []},
            medians={},
            provenance=sample_provenance,
        )
        
        generator = ThresholdProfileGenerator()
        profile = generator.generate_from_benchmark(benchmark)
        
        assert profile.get_ratio("empty_ratio") is None
    
    def test_single_value_distribution(self, sample_provenance):
        """Should handle single-value distribution."""
        benchmark = SectorBenchmark(
            sector_code="SINGLE",
            sector_name="Single Value",
            distributions={"single": [5.0]},
            medians={},
            provenance=sample_provenance,
        )
        
        generator = ThresholdProfileGenerator()
        profile = generator.generate_from_benchmark(benchmark)
        
        ratio = profile.get_ratio("single")
        assert ratio is not None
        assert ratio.p50 == 5.0
        assert ratio.p75 == 5.0
        assert ratio.p90 == 5.0
