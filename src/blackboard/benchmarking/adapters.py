"""
Benchmark Adapters (benchmark.v1)

EPIC 2: Sector-Aware Intelligence
Story 2.1: Benchmark Adapter (Data + Provenance)

This module provides adapters for loading sector benchmark data
from various sources with full provenance tracking.

Adapters:
- StaticV1Adapter: Hardcoded fallback benchmarks for common sectors
- FileBenchmarkAdapter: Load from CSV/JSON files

LOCKED RULES:
- Every load must record provenance
- Provenance includes source, timestamp, version
- Adapters are stateless; provenance per call
"""

import csv
import json
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from .models import (
    BenchmarkSource,
    BenchmarkProvenance,
    SectorBenchmark,
)


# ============================================================================
# STATIC V1 DATA - Fallback Benchmarks
# ============================================================================

STATIC_V1_VERSION = "static.v1.2024Q4"

# Industry median benchmarks for common sectors
# Based on typical financial ratio ranges
STATIC_V1_BENCHMARKS: Dict[str, Dict] = {
    "TECH": {
        "sector_name": "Technology",
        "medians": {
            "debt_to_equity": 0.45,
            "current_ratio": 2.1,
            "interest_coverage": 15.0,
            "quick_ratio": 1.8,
            "debt_to_assets": 0.25,
            "operating_margin": 0.18,
            "return_on_equity": 0.15,
        },
        "distributions": {
            "debt_to_equity": [0.1, 0.2, 0.35, 0.45, 0.6, 0.8, 1.0, 1.5],
            "current_ratio": [1.2, 1.5, 1.8, 2.1, 2.5, 3.0, 3.5],
            "interest_coverage": [5.0, 8.0, 12.0, 15.0, 20.0, 30.0, 50.0],
        },
    },
    "FINANCE": {
        "sector_name": "Financial Services",
        "medians": {
            "debt_to_equity": 2.5,
            "current_ratio": 1.2,
            "interest_coverage": 3.5,
            "quick_ratio": 0.9,
            "debt_to_assets": 0.65,
            "operating_margin": 0.25,
            "return_on_equity": 0.12,
        },
        "distributions": {
            "debt_to_equity": [1.0, 1.5, 2.0, 2.5, 3.5, 5.0, 8.0],
            "current_ratio": [0.8, 1.0, 1.1, 1.2, 1.4, 1.6],
            "interest_coverage": [1.5, 2.0, 2.8, 3.5, 5.0, 8.0],
        },
    },
    "HEALTHCARE": {
        "sector_name": "Healthcare",
        "medians": {
            "debt_to_equity": 0.65,
            "current_ratio": 1.8,
            "interest_coverage": 8.0,
            "quick_ratio": 1.4,
            "debt_to_assets": 0.35,
            "operating_margin": 0.12,
            "return_on_equity": 0.14,
        },
        "distributions": {
            "debt_to_equity": [0.2, 0.4, 0.55, 0.65, 0.85, 1.2, 1.8],
            "current_ratio": [1.0, 1.3, 1.6, 1.8, 2.2, 2.8],
            "interest_coverage": [3.0, 5.0, 6.5, 8.0, 12.0, 20.0],
        },
    },
    "INDUSTRIAL": {
        "sector_name": "Industrials",
        "medians": {
            "debt_to_equity": 0.85,
            "current_ratio": 1.5,
            "interest_coverage": 6.0,
            "quick_ratio": 1.0,
            "debt_to_assets": 0.40,
            "operating_margin": 0.10,
            "return_on_equity": 0.12,
        },
        "distributions": {
            "debt_to_equity": [0.3, 0.5, 0.7, 0.85, 1.1, 1.5, 2.0],
            "current_ratio": [1.0, 1.2, 1.4, 1.5, 1.8, 2.2],
            "interest_coverage": [2.5, 4.0, 5.0, 6.0, 8.0, 12.0],
        },
    },
    "CONSUMER": {
        "sector_name": "Consumer Goods",
        "medians": {
            "debt_to_equity": 0.70,
            "current_ratio": 1.6,
            "interest_coverage": 7.0,
            "quick_ratio": 0.8,
            "debt_to_assets": 0.38,
            "operating_margin": 0.08,
            "return_on_equity": 0.18,
        },
        "distributions": {
            "debt_to_equity": [0.2, 0.4, 0.55, 0.70, 0.95, 1.3, 1.8],
            "current_ratio": [1.0, 1.2, 1.4, 1.6, 2.0, 2.5],
            "interest_coverage": [3.0, 4.5, 6.0, 7.0, 10.0, 15.0],
        },
    },
    "ENERGY": {
        "sector_name": "Energy",
        "medians": {
            "debt_to_equity": 0.55,
            "current_ratio": 1.3,
            "interest_coverage": 5.0,
            "quick_ratio": 0.9,
            "debt_to_assets": 0.35,
            "operating_margin": 0.15,
            "return_on_equity": 0.10,
        },
        "distributions": {
            "debt_to_equity": [0.2, 0.35, 0.45, 0.55, 0.75, 1.0, 1.5],
            "current_ratio": [0.8, 1.0, 1.2, 1.3, 1.6, 2.0],
            "interest_coverage": [2.0, 3.0, 4.0, 5.0, 7.0, 12.0],
        },
    },
    "UTILITIES": {
        "sector_name": "Utilities",
        "medians": {
            "debt_to_equity": 1.20,
            "current_ratio": 0.9,
            "interest_coverage": 3.0,
            "quick_ratio": 0.7,
            "debt_to_assets": 0.50,
            "operating_margin": 0.20,
            "return_on_equity": 0.09,
        },
        "distributions": {
            "debt_to_equity": [0.6, 0.8, 1.0, 1.2, 1.5, 2.0, 2.5],
            "current_ratio": [0.6, 0.75, 0.85, 0.9, 1.1, 1.3],
            "interest_coverage": [1.5, 2.0, 2.5, 3.0, 4.0, 5.5],
        },
    },
    "MATERIALS": {
        "sector_name": "Materials",
        "medians": {
            "debt_to_equity": 0.60,
            "current_ratio": 1.7,
            "interest_coverage": 6.5,
            "quick_ratio": 1.1,
            "debt_to_assets": 0.32,
            "operating_margin": 0.12,
            "return_on_equity": 0.11,
        },
        "distributions": {
            "debt_to_equity": [0.2, 0.35, 0.5, 0.6, 0.8, 1.1, 1.5],
            "current_ratio": [1.1, 1.3, 1.5, 1.7, 2.1, 2.6],
            "interest_coverage": [3.0, 4.5, 5.5, 6.5, 9.0, 14.0],
        },
    },
}


# ============================================================================
# BASE ADAPTER
# ============================================================================

class BenchmarkAdapter(ABC):
    """
    Abstract base class for benchmark data adapters.
    
    All adapters must implement load() and return data with
    complete provenance information.
    
    Usage:
        adapter = StaticV1Adapter()
        benchmark = adapter.load("TECH")
        print(benchmark.provenance.source)  # BenchmarkSource.STATIC_V1
    """
    
    @abstractmethod
    def load(self, sector_code: str) -> Optional[SectorBenchmark]:
        """
        Load benchmark data for a sector.
        
        Args:
            sector_code: Sector identifier (e.g., "TECH", "FINANCE")
            
        Returns:
            SectorBenchmark with provenance, or None if not found
        """
        pass
    
    @abstractmethod
    def list_sectors(self) -> List[str]:
        """
        List all available sector codes.
        
        Returns:
            List of sector codes this adapter can provide
        """
        pass
    
    @abstractmethod
    def get_source_type(self) -> BenchmarkSource:
        """Return the source type for this adapter."""
        pass


# ============================================================================
# STATIC V1 ADAPTER
# ============================================================================

class StaticV1Adapter(BenchmarkAdapter):
    """
    Adapter for static v1 hardcoded benchmarks.
    
    Provides fallback benchmark data for common sectors.
    Use when external sources are unavailable.
    
    Example:
        >>> adapter = StaticV1Adapter()
        >>> benchmark = adapter.load("TECH")
        >>> benchmark.medians["debt_to_equity"]
        0.45
    """
    
    def __init__(self):
        """Initialize with static v1 data."""
        self._data = STATIC_V1_BENCHMARKS
        self._version = STATIC_V1_VERSION
    
    def load(self, sector_code: str) -> Optional[SectorBenchmark]:
        """
        Load static benchmark for a sector.
        
        Args:
            sector_code: Sector code (case-insensitive)
            
        Returns:
            SectorBenchmark with static data, or None if sector unknown
        """
        normalized_code = sector_code.upper()
        
        if normalized_code not in self._data:
            return None
        
        sector_data = self._data[normalized_code]
        
        provenance = BenchmarkProvenance(
            source=BenchmarkSource.STATIC_V1,
            source_id="static_v1_benchmarks",
            fetched_at=datetime.now(timezone.utc),
            data_version=self._version,
            sector_code=normalized_code,
            is_stale=False,
        )
        
        return SectorBenchmark(
            sector_code=normalized_code,
            sector_name=sector_data["sector_name"],
            medians=sector_data.get("medians", {}),
            distributions=sector_data.get("distributions", {}),
            provenance=provenance,
            metadata={"source": "static_v1", "version": self._version},
        )
    
    def list_sectors(self) -> List[str]:
        """List available static sectors."""
        return list(self._data.keys())
    
    def get_source_type(self) -> BenchmarkSource:
        """Return STATIC_V1 source type."""
        return BenchmarkSource.STATIC_V1


# ============================================================================
# FILE BENCHMARK ADAPTER
# ============================================================================

class FileBenchmarkAdapter(BenchmarkAdapter):
    """
    Adapter for loading benchmarks from CSV/JSON files.
    
    Supports both CSV and JSON formats. File must contain
    sector data with distributions and/or medians.
    
    Expected CSV format:
        sector_code,sector_name,ratio_key,p50,p75,p90
        TECH,Technology,debt_to_equity,0.45,0.8,1.2
        TECH,Technology,current_ratio,2.1,2.5,3.0
        
    Expected JSON format:
        {
            "version": "2024Q4",
            "sectors": {
                "TECH": {
                    "sector_name": "Technology",
                    "medians": {...},
                    "distributions": {...}
                }
            }
        }
    
    Example:
        >>> adapter = FileBenchmarkAdapter("sector_medians.csv", format="csv")
        >>> benchmark = adapter.load("TECH")
    """
    
    def __init__(
        self,
        file_path: str,
        format: str = "csv",
        data_version: Optional[str] = None,
    ):
        """
        Initialize file adapter.
        
        Args:
            file_path: Path to benchmark data file
            format: File format ("csv" or "json")
            data_version: Optional version string (defaults to file mtime)
        """
        self._file_path = Path(file_path)
        self._format = format.lower()
        self._data_version = data_version
        self._cached_data: Optional[Dict] = None
        self._cache_time: Optional[datetime] = None
        
        if self._format not in ("csv", "json"):
            raise ValueError(f"Unsupported format: {format}. Use 'csv' or 'json'")
    
    def _load_file(self) -> Dict[str, Dict]:
        """Load and parse the data file."""
        if not self._file_path.exists():
            raise FileNotFoundError(f"Benchmark file not found: {self._file_path}")
        
        if self._format == "json":
            return self._load_json()
        else:
            return self._load_csv()
    
    def _load_json(self) -> Dict[str, Dict]:
        """Load JSON format file."""
        with open(self._file_path, 'r') as f:
            data = json.load(f)
        
        if "sectors" in data:
            self._data_version = data.get("version", self._data_version)
            return data["sectors"]
        return data
    
    def _load_csv(self) -> Dict[str, Dict]:
        """Load CSV format file and convert to sector dict."""
        sectors: Dict[str, Dict] = {}
        
        with open(self._file_path, 'r', newline='') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                sector_code = row.get("sector_code", "").upper()
                if not sector_code:
                    continue
                
                if sector_code not in sectors:
                    sectors[sector_code] = {
                        "sector_name": row.get("sector_name", sector_code),
                        "medians": {},
                        "distributions": {},
                    }
                
                ratio_key = row.get("ratio_key")
                if ratio_key:
                    # Extract p50 as median
                    p50 = row.get("p50") or row.get("median")
                    if p50:
                        sectors[sector_code]["medians"][ratio_key] = float(p50)
                    
                    # Build distribution from percentiles if available
                    dist = []
                    for pct in ["p10", "p25", "p50", "p75", "p90"]:
                        if pct in row and row[pct]:
                            dist.append(float(row[pct]))
                    if dist:
                        sectors[sector_code]["distributions"][ratio_key] = dist
        
        return sectors
    
    def _get_data(self) -> Dict[str, Dict]:
        """Get cached or fresh data."""
        if self._cached_data is None:
            self._cached_data = self._load_file()
            self._cache_time = datetime.now(timezone.utc)
        return self._cached_data
    
    def load(self, sector_code: str) -> Optional[SectorBenchmark]:
        """
        Load benchmark for a sector from file.
        
        Args:
            sector_code: Sector code to load
            
        Returns:
            SectorBenchmark with file provenance, or None if not found
        """
        try:
            data = self._get_data()
        except FileNotFoundError:
            return None
        
        normalized_code = sector_code.upper()
        
        if normalized_code not in data:
            return None
        
        sector_data = data[normalized_code]
        
        # Determine data version
        version = self._data_version
        if not version:
            mtime = datetime.fromtimestamp(
                self._file_path.stat().st_mtime,
                tz=timezone.utc
            )
            version = mtime.strftime("%Y%m%d")
        
        provenance = BenchmarkProvenance(
            source=BenchmarkSource.FILE_FEED,
            source_id=str(self._file_path),
            fetched_at=datetime.now(timezone.utc),
            data_version=version,
            sector_code=normalized_code,
            is_stale=False,
        )
        
        return SectorBenchmark(
            sector_code=normalized_code,
            sector_name=sector_data.get("sector_name", normalized_code),
            medians=sector_data.get("medians", {}),
            distributions=sector_data.get("distributions", {}),
            provenance=provenance,
            metadata={
                "source_file": str(self._file_path),
                "format": self._format,
            },
        )
    
    def list_sectors(self) -> List[str]:
        """List sectors available in the file."""
        try:
            data = self._get_data()
            return list(data.keys())
        except FileNotFoundError:
            return []
    
    def get_source_type(self) -> BenchmarkSource:
        """Return FILE_FEED source type."""
        return BenchmarkSource.FILE_FEED
    
    def refresh(self) -> None:
        """Clear cache to force reload on next access."""
        self._cached_data = None
        self._cache_time = None
