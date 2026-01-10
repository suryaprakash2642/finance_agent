"""
Base Transformer - Shared utilities for all analyst transformers.

Contains common functions used across Debt, QoE, Liquidity, and Asset Quality transformers.
"""

from typing import Dict, List, Any, Optional


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safely divide two numbers, returning default if denominator is zero."""
    try:
        num = float(numerator) if numerator is not None else 0
        denom = float(denominator) if denominator is not None else 0
        if denom == 0:
            return default
        return num / denom
    except (ValueError, TypeError):
        return default


def compute_cagr(values: List[float], num_years: int) -> Optional[float]:
    """
    Compute Compound Annual Growth Rate.
    
    CAGR = ((End Value / Start Value) ^ (1/years)) - 1
    """
    if num_years <= 0 or len(values) < 2:
        return None
    start_val = values[0]
    end_val = values[-1]
    if start_val <= 0:
        return None
    ratio = end_val / start_val
    if ratio < 0:
        return None
    return (ratio ** (1 / num_years) - 1) * 100


def compute_yoy_change(current: float, previous: float) -> Optional[float]:
    """Compute year-over-year percentage change."""
    if previous == 0:
        return None
    return ((current - previous) / abs(previous)) * 100


def get_trend_direction(start_val: float, end_val: float, threshold: float = 0.05) -> str:
    """
    Determine trend direction based on start and end values.
    
    Args:
        start_val: Starting value
        end_val: Ending value
        threshold: Percentage threshold for "stable" (default 5%)
    
    Returns:
        "increasing", "decreasing", or "stable"
    """
    if start_val == 0:
        return "increasing" if end_val > 0 else "stable"
    
    change_pct = (end_val - start_val) / abs(start_val)
    
    if change_pct > threshold:
        return "increasing"
    elif change_pct < -threshold:
        return "decreasing"
    else:
        return "stable"


def compute_series_trend(series: List[float]) -> Dict[str, Any]:
    """
    Compute comprehensive trend statistics for a time series.
    
    Returns:
        Dict with start, end, change, direction, cagr, yoy_changes
    """
    if not series or len(series) < 2:
        return {"insufficient_data": True}
    
    num_years = len(series) - 1
    
    # YoY changes
    yoy_changes = []
    for i in range(1, len(series)):
        yoy = compute_yoy_change(series[i], series[i-1])
        if yoy is not None:
            yoy_changes.append(round(yoy, 2))
    
    return {
        "start_value": round(series[0], 2),
        "end_value": round(series[-1], 2),
        "absolute_change": round(series[-1] - series[0], 2),
        "direction": get_trend_direction(series[0], series[-1]),
        "cagr": round(compute_cagr(series, num_years), 2) if compute_cagr(series, num_years) else None,
        "yoy_changes": yoy_changes,
        "avg_yoy": round(sum(yoy_changes) / len(yoy_changes), 2) if yoy_changes else 0,
        "series": [round(v, 2) for v in series],
    }


def format_trend_summary(trends: Dict[str, Any], analyst_type: str) -> str:
    """
    Format trend data into a human-readable summary for LLM consumption.
    
    Args:
        trends: Dictionary of computed trends
        analyst_type: Type of analysis (debt, liquidity, qoe, asset)
    
    Returns:
        Formatted string summary
    """
    period = trends.get("analysis_period", {})
    start_year = period.get("start_year", "N/A")
    end_year = period.get("end_year", "N/A")
    
    return f"{analyst_type.upper()} Trend Analysis ({start_year}-{end_year})"
