"""
Liquidity Scoring Module

Provides deterministic scoring for liquidity analysis.
"""

from typing import Dict, List, Tuple, Any

from .base import BaseScorer, MetricThreshold, MetricDirection


class LiquidityScorer(BaseScorer):
    """
    Liquidity Analysis Scorer
    
    Dimensions:
    - Ratio Health (30%): Current, quick, cash ratios
    - Cash Coverage (25%): CFO vs short-term obligations
    - Working Capital (20%): NWC health and changes
    - Runway (15%): Cash runway and stress indicators
    - Trend (10%): CFO margin direction
    """
    
    @property
    def analysis_type(self) -> str:
        return "liquidity"
    
    def get_dimensions(self) -> Dict[str, Tuple[float, List[str]]]:
        return {
            "Ratio Health": (0.30, [
                "current_ratio",
                "quick_ratio",
                "cash_ratio",
            ]),
            "Cash Coverage": (0.25, [
                "cfo_to_st_debt",
                "cash_interest_coverage",
                "cfo_margin",
            ]),
            "Working Capital": (0.20, [
                "nwc_to_revenue",
                "net_working_capital",
            ]),
            "Runway": (0.15, [
                "cash_runway_months",
                "cash_to_st_debt",
            ]),
            "Trend": (0.10, [
                "cfo",
                "working_capital_changes",
            ]),
        }
    
    def get_thresholds(self) -> Dict[str, MetricThreshold]:
        return {
            # Ratio Health (higher is better)
            "current_ratio": MetricThreshold(
                green=2.0, yellow=1.5, orange=1.0,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "quick_ratio": MetricThreshold(
                green=1.5, yellow=1.0, orange=0.7,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "cash_ratio": MetricThreshold(
                green=0.5, yellow=0.3, orange=0.15,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # Cash Coverage (higher is better)
            "cfo_to_st_debt": MetricThreshold(
                green=1.5, yellow=0.8, orange=0.3,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "cash_interest_coverage": MetricThreshold(
                green=4.0, yellow=2.0, orange=1.0,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "cfo_margin": MetricThreshold(
                green=0.15, yellow=0.08, orange=0.03,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # Working Capital (higher is better for NWC)
            "nwc_to_revenue": MetricThreshold(
                green=0.15, yellow=0.08, orange=0.02,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "net_working_capital": MetricThreshold(
                green=100, yellow=0, orange=-50,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # Runway (higher is better)
            "cash_runway_months": MetricThreshold(
                green=12, yellow=6, orange=3,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "cash_to_st_debt": MetricThreshold(
                green=2.0, yellow=1.0, orange=0.5,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # Trend (higher CFO is better)
            "cfo": MetricThreshold(
                green=100, yellow=0, orange=-50,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "working_capital_changes": MetricThreshold(
                green=50, yellow=0, orange=-50,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
        }
