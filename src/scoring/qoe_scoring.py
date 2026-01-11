"""
Quality of Earnings (QoE) Scoring Module

Provides deterministic scoring for earnings quality analysis.
"""

from typing import Dict, List, Tuple, Any

from .base import BaseScorer, MetricThreshold, MetricDirection


class QoEScorer(BaseScorer):
    """
    Quality of Earnings Scorer
    
    Dimensions:
    - Cash Alignment (30%): CFO vs reported profits
    - Accruals Quality (25%): Earnings sustainability
    - Recurring Income (20%): Dependence on one-time items
    - Expense Quality (15%): Cost structure stability
    - RPT Risk (10%): Related party transaction exposure
    """
    
    @property
    def analysis_type(self) -> str:
        return "qoe"
    
    def get_dimensions(self) -> Dict[str, Tuple[float, List[str]]]:
        return {
            "Cash Alignment": (0.30, [
                "cfo_to_net_profit",
                "cfo_to_ebitda",
                "accrual_gap",
            ]),
            "Accruals Quality": (0.25, [
                "accruals_ratio",
                "revenue_receivables_gap",
                "inventory_revenue_gap",
            ]),
            "Recurring Income": (0.20, [
                "other_income_to_pbt",
                "non_operating_income_share",
            ]),
            "Expense Quality": (0.15, [
                "expense_to_revenue",
                "operating_margin",
            ]),
            "RPT Risk": (0.10, [
                "rpt_sales_to_revenue",
                "rpt_receivables_to_trade",
            ]),
        }
    
    def get_thresholds(self) -> Dict[str, MetricThreshold]:
        return {
            # Cash Alignment (higher CFO/profit ratio is better)
            "cfo_to_net_profit": MetricThreshold(
                green=1.0, yellow=0.7, orange=0.4,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "cfo_to_ebitda": MetricThreshold(
                green=0.9, yellow=0.6, orange=0.3,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            "accrual_gap": MetricThreshold(
                green=0.05, yellow=0.15, orange=0.30,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Accruals Quality (lower accruals ratio is better)
            "accruals_ratio": MetricThreshold(
                green=0.05, yellow=0.10, orange=0.15,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "revenue_receivables_gap": MetricThreshold(
                green=0.05, yellow=0.10, orange=0.20,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "inventory_revenue_gap": MetricThreshold(
                green=0.05, yellow=0.10, orange=0.20,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Recurring Income (lower other income dependence is better)
            "other_income_to_pbt": MetricThreshold(
                green=0.10, yellow=0.20, orange=0.30,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "non_operating_income_share": MetricThreshold(
                green=0.10, yellow=0.20, orange=0.35,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            
            # Expense Quality (higher margin is better)
            "expense_to_revenue": MetricThreshold(
                green=0.85, yellow=0.92, orange=0.97,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "operating_margin": MetricThreshold(
                green=0.15, yellow=0.08, orange=0.03,
                direction=MetricDirection.HIGHER_IS_BETTER
            ),
            
            # RPT Risk (lower RPT exposure is better)
            "rpt_sales_to_revenue": MetricThreshold(
                green=0.05, yellow=0.15, orange=0.25,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
            "rpt_receivables_to_trade": MetricThreshold(
                green=0.05, yellow=0.15, orange=0.25,
                direction=MetricDirection.LOWER_IS_BETTER
            ),
        }
