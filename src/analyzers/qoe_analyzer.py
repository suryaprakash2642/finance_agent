"""
Quality of Earnings (QOE) Metrics Calculator
Calculates earnings quality indicators from raw financial data.
"""

from typing import Dict, List, Any


def get_required_fields() -> List[str]:
    """Return list of required fields from raw financial data."""
    return [
        "net_income",
        "operating_cash_flow",
        "total_assets",
        "revenue",
        "accounts_receivable",
        "inventory",
        "cost_of_goods_sold",
        "depreciation",
        "capital_expenditures",
        "working_capital",
        "non_recurring_items",
    ]


def calculate_qoe_metrics(data: Dict[str, Any]) -> Dict[str, float]:
    """
    Calculate Quality of Earnings metrics.
    
    Args:
        data: Dictionary with 'metrics' key containing year-wise data
        
    Returns:
        Dictionary of calculated QOE metrics
    """
    if "metrics" not in data:
        raise ValueError("Input data must contain 'metrics' key")
    
    metrics_by_year = data["metrics"]
    years = sorted(metrics_by_year.keys())
    latest_year = max(years)
    latest = metrics_by_year[latest_year]
    
    # Get values with defaults
    net_income = latest.get("net_income", 0)
    operating_cash_flow = latest.get("operating_cash_flow", 0)
    total_assets = latest.get("total_assets", 1)  # Avoid division by zero
    revenue = latest.get("revenue", 1)
    accounts_receivable = latest.get("accounts_receivable", 0)
    inventory = latest.get("inventory", 0)
    cogs = latest.get("cost_of_goods_sold", 1)
    depreciation = latest.get("depreciation", 0)
    capex = latest.get("capital_expenditures", 1)
    non_recurring = latest.get("non_recurring_items", 0)
    
    # Calculate Accruals Ratio: (Net Income - OCF) / Total Assets
    # Higher = more accruals = potential earnings manipulation
    accruals_ratio = (net_income - operating_cash_flow) / total_assets if total_assets > 0 else 0
    
    # Cash Conversion: OCF / Net Income
    # Lower = poor quality (earnings not backed by cash)
    cash_conversion = operating_cash_flow / net_income if net_income > 0 else 0
    
    # Revenue Quality: Assume cash from customers ≈ Revenue - ΔAR
    # Simplified: higher AR growth = lower revenue quality
    revenue_quality = 1.0 - (accounts_receivable / revenue) if revenue > 0 else 0
    revenue_quality = max(0, min(1.0, revenue_quality))  # Clamp to [0, 1]
    
    # Working Capital Change as % of Revenue
    # Calculate if we have historical data
    working_capital_change = 0.0
    if len(years) >= 2:
        prev_year = years[-2]
        prev_wc = metrics_by_year[prev_year].get("working_capital", 0)
        curr_wc = latest.get("working_capital", 0)
        wc_change = curr_wc - prev_wc
        working_capital_change = wc_change / revenue if revenue > 0 else 0
    
    # Non-Recurring Items as % of Net Income
    non_recurring_ratio = abs(non_recurring) / abs(net_income) if net_income != 0 else 0
    
    # Depreciation Ratio: Depreciation / CapEx
    # Very high = may be delaying CapEx (red flag)
    depreciation_ratio = depreciation / capex if capex > 0 else 0
    
    # Days Sales Outstanding: (AR / Revenue) * 365
    # Higher = slower collections = potential revenue recognition issues
    days_sales_outstanding = (accounts_receivable / revenue) * 365 if revenue > 0 else 0
    
    # Inventory Turnover: COGS / Inventory
    # Lower = slower moving inventory = potential obsolescence
    inventory_turnover = cogs / inventory if inventory > 0 else 0
    
    # CapEx Intensity: CapEx / Revenue
    capex_intensity = capex / revenue if revenue > 0 else 0
    
    # Free Cash Flow Margin: (OCF - CapEx) / Revenue
    free_cash_flow = operating_cash_flow - capex
    free_cash_flow_margin = free_cash_flow / revenue if revenue > 0 else 0
    
    return {
        "accruals_ratio": round(accruals_ratio, 4),
        "cash_conversion": round(cash_conversion, 4),
        "revenue_quality": round(revenue_quality, 4),
        "working_capital_change": round(working_capital_change, 4),
        "non_recurring_items": round(non_recurring_ratio, 4),
        "depreciation_ratio": round(depreciation_ratio, 4),
        "days_sales_outstanding": round(days_sales_outstanding, 2),
        "inventory_turnover": round(inventory_turnover, 2),
        "capex_intensity": round(capex_intensity, 4),
        "free_cash_flow_margin": round(free_cash_flow_margin, 4),
    }
