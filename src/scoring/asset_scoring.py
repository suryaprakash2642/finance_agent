"""
Asset Quality Scoring Module

Provides deterministic scoring for asset quality analysis.
"""

from typing import Dict, List, Tuple, Any

from .base import BaseScorer, MetricThreshold, MetricDirection


class AssetScorer(BaseScorer):
    """
    Asset Quality Scorer
    
    Dimensions:
    - Composition (20%): Tangible vs intangible asset mix
    - Utilization (25%): Asset turnover and productivity
    - Receivables Quality (20%): Collection risk
    - Inventory Quality (15%): Stale inventory risk
    - Earnings Backing (20%): CFO support for asset base
    """
    
    @property
    def analysis_type(self) -> str:
        return "asset"
    
    def get_dimensions(self) -> Dict[str, Tuple[float, List[str]]]:
        return {
            "Composition": (0.20, [
                "intangibles_to_total",
                "tangibles_to_total",
                "accum_dep_to_gross",
            ]),
            "Utilization": (0.25, [
                "asset_turnover",
                "fixed_asset_turnover",
                "capital_intensity",
            ]),
            "Receivables Quality": (0.20, [
                "receivables_to_revenue",
                "receivables_growth_gap",
            ]),
            "Inventory Quality": (0.15, [
                "inventory_to_revenue",
                "inventory_growth_gap",
            ]),
            "Earnings Backing": (0.20, [
                "cfo_to_assets",
                "ebitda_to_assets",
                "operating_profit_to_assets",
            ]),
        }
    
    def get_thresholds(self) -> Dict[str, MetricThreshold]:
        return {
            # Composition (lower intangibles is generally safer)
            "intangibles_to_total": MetricThreshold(
                green=0.10, yellow=0.20, orange=0.30,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "tangibles_to_total": MetricThreshold(
                green=0.50, yellow=0.35, orange=0.20,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "accum_dep_to_gross": MetricThreshold(
                green=0.40, yellow=0.60, orange=0.75,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Utilization (higher turnover is better)
            "asset_turnover": MetricThreshold(
                green=1.5, yellow=1.0, orange=0.6,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "fixed_asset_turnover": MetricThreshold(
                green=3.0, yellow=2.0, orange=1.0,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "capital_intensity": MetricThreshold(
                green=0.3, yellow=0.5, orange=0.7,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Receivables Quality (lower is better)
            "receivables_to_revenue": MetricThreshold(
                green=0.10, yellow=0.18, orange=0.25,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "receivables_growth_gap": MetricThreshold(
                green=0.0, yellow=0.10, orange=0.20,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Inventory Quality (lower is better)
            "inventory_to_revenue": MetricThreshold(
                green=0.08, yellow=0.15, orange=0.25,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "inventory_growth_gap": MetricThreshold(
                green=0.0, yellow=0.10, orange=0.20,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Earnings Backing (higher is better)
            "cfo_to_assets": MetricThreshold(
                green=0.12, yellow=0.06, orange=0.02,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "ebitda_to_assets": MetricThreshold(
                green=0.15, yellow=0.08, orange=0.04,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "operating_profit_to_assets": MetricThreshold(
                green=0.12, yellow=0.06, orange=0.02,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
        }
