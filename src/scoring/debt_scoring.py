"""
Debt Scoring Module

Provides deterministic scoring for debt analysis.
"""

from typing import Dict, List, Tuple, Any

from .base import BaseScorer, MetricThreshold, MetricDirection


class DebtScorer(BaseScorer):
    """
    Debt Analysis Scorer
    
    Dimensions:
    - Leverage (25%): Debt levels relative to equity/assets
    - Coverage (25%): Ability to service debt
    - Liquidity (20%): Short-term payment ability
    - Sustainability (15%): Cash flow vs debt obligations
    - Trend (15%): Is debt situation improving/worsening
    """
    
    @property
    def analysis_type(self) -> str:
        return "debt"
    
    def get_dimensions(self) -> Dict[str, Tuple[float, List[str]]]:
        return {
            "Leverage": (0.25, [
                "total_debt_to_equity",
                "debt_to_assets",
                "debt_to_ebitda",
            ]),
            "Coverage": (0.25, [
                "interest_coverage",
                "ocf_to_debt",
                "interest_cash_coverage",
            ]),
            "Liquidity": (0.20, [
                "current_ratio",
                "quick_ratio",
                "cash_to_st_debt",
            ]),
            "Sustainability": (0.15, [
                "ocf_to_total_debt",
                "free_cash_flow",
                "debt_service_coverage",
            ]),
            "Trend": (0.15, [
                "debt_cagr",
                "leverage_trend",
            ]),
        }
    
    def get_thresholds(self) -> Dict[str, MetricThreshold]:
        return {
            # Leverage metrics (lower is better)
            "total_debt_to_equity": MetricThreshold(
                green=1.0, yellow=2.0, orange=3.0,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "debt_to_assets": MetricThreshold(
                green=0.3, yellow=0.5, orange=0.6,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "debt_to_ebitda": MetricThreshold(
                green=2.0, yellow=3.0, orange=4.0,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Coverage metrics (higher is better)
            "interest_coverage": MetricThreshold(
                green=4.0, yellow=2.5, orange=1.5,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "ocf_to_debt": MetricThreshold(
                green=0.3, yellow=0.15, orange=0.05,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "interest_cash_coverage": MetricThreshold(
                green=3.0, yellow=1.5, orange=0.5,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # Liquidity metrics (higher is better)
            "current_ratio": MetricThreshold(
                green=2.0, yellow=1.5, orange=1.0,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "quick_ratio": MetricThreshold(
                green=1.5, yellow=1.0, orange=0.7,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "cash_to_st_debt": MetricThreshold(
                green=2.0, yellow=1.0, orange=0.5,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # Sustainability metrics (higher is better)
            "ocf_to_total_debt": MetricThreshold(
                green=0.25, yellow=0.15, orange=0.05,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "free_cash_flow": MetricThreshold(
                green=100, yellow=0, orange=-50,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "debt_service_coverage": MetricThreshold(
                green=1.5, yellow=1.2, orange=1.0,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # Trend metrics (lower CAGR is better for debt)
            "debt_cagr": MetricThreshold(
                green=0.05, yellow=0.15, orange=0.25,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            # leverage_trend: -1 = improving, 0 = stable, 1 = worsening
            "leverage_trend": MetricThreshold(
                green=-0.5, yellow=0.0, orange=0.5,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
        }
