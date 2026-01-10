"""
Debt Analysis Metrics Calculator
Extracts and calculates debt-focused financial metrics from raw financial data.
"""

from typing import Dict, List, Any


def get_required_fields() -> List[str]:
    """Return list of required fields from raw financial data."""
    return [
        "total_assets",
        "total_liabilities",
        "total_equity",
        "total_debt",
        "ebitda",
        "interest_expense",
        "current_assets",
        "current_liabilities",
        "cash",
        "operating_cash_flow",
        "net_income",
    ]


def calculate_debt_metrics(data: Dict[str, Any]) -> Dict[str, float]:
    """
    Calculate debt-focused financial metrics.
    
    Args:
        data: Dictionary with 'metrics' key containing year-wise data
        
    Returns:
        Dictionary of calculated debt metrics
    """
    if "metrics" not in data:
        raise ValueError("Input data must contain 'metrics' key")
    
    metrics_by_year = data["metrics"]
    years = sorted(metrics_by_year.keys())
    latest_year = max(years)
    latest = metrics_by_year[latest_year]
    
    # Calculate debt metrics
    debt_to_equity = latest.get("debt_to_equity", 0)
    interest_coverage = latest.get("interest_coverage", 0)
    quick_ratio = latest.get("quick_ratio", 0)
    debt_to_ebitda = latest.get("debt_to_ebitda", 0)
    ocf_to_debt = latest.get("ocf_to_debt", 0)
    current_ratio = latest.get("current_ratio", 0)
    operating_cash_flow = latest.get("operating_cash_flow", 0)
    roe = latest.get("roe", 0)
    net_margin = latest.get("net_margin", 0)
    
    # Calculate debt CAGR if we have historical data
    debt_cagr = 0.0
    if len(years) >= 2:
        oldest_year = min(years)
        oldest_debt = metrics_by_year[oldest_year].get("total_debt", 0)
        latest_debt = latest.get("total_debt", 0)
        
        if oldest_debt > 0:
            n_years = len(years) - 1
            debt_cagr = ((latest_debt / oldest_debt) ** (1 / n_years) - 1) * 100
    else:
        debt_cagr = latest.get("debt_cagr", 0)
    
    return {
        "debt_to_equity": debt_to_equity,
        "interest_coverage": interest_coverage,
        "quick_ratio": quick_ratio,
        "debt_to_ebitda": debt_to_ebitda,
        "ocf_to_debt": ocf_to_debt,
        "debt_cagr": debt_cagr,
        "current_ratio": current_ratio,
        "operating_cash_flow": operating_cash_flow,
        "roe": roe,
        "net_margin": net_margin,
    }
