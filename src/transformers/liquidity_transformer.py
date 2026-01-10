"""
Liquidity Analyst Transformer

Computes metrics and trends specific to liquidity analysis:
- Balance-sheet liquidity components
- Liquidity ratios (current, quick, cash)
- Working capital metrics
- Cash-flow liquidity
- Liquidity runway / stress indicators
"""

from typing import Dict, List, Any, Optional
from .base_transformer import safe_divide, compute_cagr, compute_yoy_change, get_trend_direction, compute_series_trend


def compute_liquidity_metrics(year_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute comprehensive liquidity metrics for a single year.
    
    Categories:
    - Balance-Sheet Liquidity
    - Liquidity Ratios
    - Working Capital Metrics
    - Cash-Flow Liquidity
    - Liquidity Runway / Stress
    """
    
    # ============================================================================
    # EXTRACT BASE VALUES
    # ============================================================================
    
    # Balance-Sheet Liquidity Components
    cash = year_data.get('cash_equivalents', 0)
    receivables = year_data.get('trade_receivables', 0)
    inventories = year_data.get('inventories', 0)
    loans_advances = year_data.get('loans_n_advances', 0)
    other_current_assets = year_data.get('other_asset_items', 0)
    
    short_term_debt = year_data.get('short_term_debt', 0)
    payables = year_data.get('trade_payables', 0)
    advance_from_customers = year_data.get('advance_from_customers', 0)
    other_current_liabilities = year_data.get('other_liability_items', 0)
    
    # Income Statement
    revenue = year_data.get('revenue', 0)
    operating_profit = year_data.get('operating_profit', 0)
    
    # Cash Flow Statement
    ocf = year_data.get('cash_from_operating_activity', 0)
    capex = abs(year_data.get('fixed_assets_purchased', 0))
    interest_paid = abs(year_data.get('interest_paid_fin', 0))
    working_capital_changes = year_data.get('working_capital_changes', 0)
    
    # Derived Values
    current_assets = cash + receivables + inventories + loans_advances
    current_liabilities = payables + advance_from_customers + short_term_debt
    quick_assets = cash + receivables + loans_advances  # Exclude inventory
    
    # ============================================================================
    # COMPUTE METRICS
    # ============================================================================
    
    metrics = {
        # Meta
        'year': year_data.get('year'),
        
        # ========================================================================
        # BALANCE-SHEET LIQUIDITY
        # ========================================================================
        'cash': cash,
        'trade_receivables': receivables,
        'inventories': inventories,
        'loans_advances': loans_advances,
        'other_current_assets': other_current_assets,
        'total_current_assets': current_assets,
        
        'short_term_debt': short_term_debt,
        'trade_payables': payables,
        'advance_from_customers': advance_from_customers,
        'other_current_liabilities': other_current_liabilities,
        'total_current_liabilities': current_liabilities,
        
        # ========================================================================
        # LIQUIDITY RATIOS
        # ========================================================================
        'current_ratio': safe_divide(current_assets, current_liabilities),
        'quick_ratio': safe_divide(quick_assets, current_liabilities),
        'cash_ratio': safe_divide(cash, current_liabilities),
        'cash_to_st_debt': safe_divide(cash, short_term_debt),
        'cash_recv_to_payables': safe_divide(cash + receivables, payables),
        'receivables_to_payables': safe_divide(receivables, payables),
        
        # ========================================================================
        # WORKING CAPITAL METRICS
        # ========================================================================
        'net_working_capital': current_assets - current_liabilities,
        'nwc_to_revenue': safe_divide(current_assets - current_liabilities, revenue),
        'working_capital_changes': working_capital_changes,
        
        # ========================================================================
        # CASH-FLOW LIQUIDITY
        # ========================================================================
        'cfo': ocf,
        'cfo_margin': safe_divide(ocf, revenue),
        'cfo_to_operating_profit': safe_divide(ocf, operating_profit),
        'cfo_to_st_debt': safe_divide(ocf, short_term_debt),
        'cash_interest_coverage': safe_divide(ocf, interest_paid) if interest_paid > 0 else 999,
        
        # ========================================================================
        # LIQUIDITY RUNWAY / STRESS
        # ========================================================================
        'cash_runway_months': safe_divide(cash * 12, abs(ocf)) if ocf < 0 else 999,  # Only meaningful if burning cash
        'capex_burden': safe_divide(capex, ocf) if ocf > 0 else 999,  # Capex as % of OCF
        
        # ========================================================================
        # ADDITIONAL CONTEXT
        # ========================================================================
        'revenue': revenue,
        'operating_profit': operating_profit,
        'capex': capex,
    }
    
    return metrics


def compute_liquidity_trends(years_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compute comprehensive liquidity trend analysis.
    
    Tracks 12 key trends for liquidity assessment.
    """
    if len(years_data) < 2:
        return {"insufficient_data": True, "years_available": len(years_data)}
    
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    num_years = len(sorted_years)
    
    # ============================================================================
    # EXTRACT TIME SERIES
    # ============================================================================
    
    cash_series = [y.get('cash_equivalents', 0) for y in sorted_years]
    receivables_series = [y.get('trade_receivables', 0) for y in sorted_years]
    payables_series = [y.get('trade_payables', 0) for y in sorted_years]
    inventory_series = [y.get('inventories', 0) for y in sorted_years]
    st_debt_series = [y.get('short_term_debt', 0) for y in sorted_years]
    ocf_series = [y.get('cash_from_operating_activity', 0) for y in sorted_years]
    wc_changes_series = [y.get('working_capital_changes', 0) for y in sorted_years]
    revenue_series = [y.get('revenue', 0) for y in sorted_years]
    
    # Compute derived series
    nwc_series = []
    current_ratio_series = []
    quick_ratio_series = []
    cash_ratio_series = []
    cfo_margin_series = []
    cfo_st_debt_series = []
    
    for y in sorted_years:
        cash = y.get('cash_equivalents', 0)
        recv = y.get('trade_receivables', 0)
        inv = y.get('inventories', 0)
        loans = y.get('loans_n_advances', 0)
        pay = y.get('trade_payables', 0)
        adv = y.get('advance_from_customers', 0)
        st_debt = y.get('short_term_debt', 0)
        ocf = y.get('cash_from_operating_activity', 0)
        rev = y.get('revenue', 0)
        
        ca = cash + recv + inv + loans
        cl = pay + adv + st_debt
        qa = cash + recv + loans
        
        nwc_series.append(ca - cl)
        current_ratio_series.append(safe_divide(ca, cl))
        quick_ratio_series.append(safe_divide(qa, cl))
        cash_ratio_series.append(safe_divide(cash, cl))
        cfo_margin_series.append(safe_divide(ocf, rev))
        cfo_st_debt_series.append(safe_divide(ocf, st_debt))
    
    # ============================================================================
    # BUILD TRENDS DICTIONARY
    # ============================================================================
    
    trends = {
        "analysis_period": {
            "start_year": sorted_years[0]['year'],
            "end_year": sorted_years[-1]['year'],
            "num_years": num_years,
        },
        
        # Balance Sheet Trends
        "cash_trend": compute_series_trend(cash_series),
        "receivables_trend": compute_series_trend(receivables_series),
        "payables_trend": compute_series_trend(payables_series),
        "inventory_trend": compute_series_trend(inventory_series),
        
        # Working Capital Trends
        "nwc_trend": compute_series_trend(nwc_series),
        "wc_changes_trend": compute_series_trend(wc_changes_series),
        
        # Cash Flow Trends
        "cfo_trend": compute_series_trend(ocf_series),
        "cfo_margin_trend": compute_series_trend(cfo_margin_series),
        "cfo_st_debt_trend": compute_series_trend(cfo_st_debt_series),
        
        # Ratio Trends
        "cash_ratio_trend": compute_series_trend(cash_ratio_series),
        "current_ratio_trend": compute_series_trend(current_ratio_series),
        "quick_ratio_trend": compute_series_trend(quick_ratio_series),
        
        "trend_signals": [],
        "liquidity_trajectory": "stable",
    }
    
    # ============================================================================
    # GENERATE TREND SIGNALS
    # ============================================================================
    
    signals = []
    
    # Cash trend signals
    if trends["cash_trend"]["direction"] == "decreasing":
        if trends["cash_trend"]["cagr"] and trends["cash_trend"]["cagr"] < -15:
            signals.append("CASH_BURN: Cash declining >15% annually - liquidity stress")
        else:
            signals.append("CASH_DECLINING: Cash balance trending downward")
    elif trends["cash_trend"]["direction"] == "increasing":
        signals.append("CASH_BUILD: Cash balance improving")
    
    # Current ratio signals
    if trends["current_ratio_trend"]["end_value"] < 1.0:
        signals.append("CURRENT_RATIO_WEAK: Current ratio below 1.0 - solvency risk")
    elif trends["current_ratio_trend"]["direction"] == "decreasing":
        signals.append("LIQUIDITY_DETERIORATING: Current ratio trending downward")
    elif trends["current_ratio_trend"]["end_value"] > 2.0:
        signals.append("STRONG_LIQUIDITY: Current ratio exceeds 2.0")
    
    # CFO signals
    if ocf_series[-1] < 0:
        signals.append("NEGATIVE_CFO: Operating cash flow is negative - cash burn")
    elif trends["cfo_trend"]["direction"] == "decreasing":
        signals.append("CFO_DECLINING: Operating cash flow trending downward")
    elif trends["cfo_trend"]["direction"] == "increasing":
        signals.append("CFO_IMPROVING: Operating cash flow strengthening")
    
    # Working capital signals
    if trends["nwc_trend"]["end_value"] < 0:
        signals.append("NEGATIVE_NWC: Net working capital is negative - short-term stress")
    elif trends["nwc_trend"]["direction"] == "decreasing":
        signals.append("NWC_DECLINING: Working capital position weakening")
    
    # Receivables vs Payables imbalance
    recv_growth = trends["receivables_trend"].get("cagr", 0) or 0
    pay_growth = trends["payables_trend"].get("cagr", 0) or 0
    if recv_growth > pay_growth + 10:
        signals.append("RECEIVABLES_OUTPACING: Receivables growing faster than payables - collection concern")
    
    trends["trend_signals"] = signals
    
    # ============================================================================
    # DETERMINE LIQUIDITY TRAJECTORY
    # ============================================================================
    
    risk_score = 0
    
    if trends["cash_trend"]["direction"] == "decreasing":
        risk_score += 1
    if trends["current_ratio_trend"]["end_value"] < 1.0:
        risk_score += 2
    if trends["current_ratio_trend"]["direction"] == "decreasing":
        risk_score += 1
    if ocf_series[-1] < 0:
        risk_score += 2
    if trends["cfo_trend"]["direction"] == "decreasing":
        risk_score += 1
    if trends["nwc_trend"]["end_value"] < 0:
        risk_score += 2
    
    # Positive factors
    if trends["cash_trend"]["direction"] == "increasing":
        risk_score -= 1
    if trends["current_ratio_trend"]["end_value"] > 1.5:
        risk_score -= 1
    if trends["cfo_trend"]["direction"] == "increasing":
        risk_score -= 1
    
    if risk_score >= 5:
        trends["liquidity_trajectory"] = "worsening_significantly"
    elif risk_score >= 3:
        trends["liquidity_trajectory"] = "worsening"
    elif risk_score <= -2:
        trends["liquidity_trajectory"] = "improving"
    else:
        trends["liquidity_trajectory"] = "stable"
    
    # ============================================================================
    # CREATE LLM SUMMARY
    # ============================================================================
    
    trends["llm_summary"] = f"""
Liquidity Trend Analysis ({trends['analysis_period']['start_year']}-{trends['analysis_period']['end_year']}):
- Cash Balance: {trends['cash_trend']['direction']} ({trends['cash_trend']['start_value']} → {trends['cash_trend']['end_value']})
- Current Ratio: {trends['current_ratio_trend']['direction']} ({trends['current_ratio_trend']['start_value']:.2f} → {trends['current_ratio_trend']['end_value']:.2f})
- Quick Ratio: {trends['quick_ratio_trend']['direction']} ({trends['quick_ratio_trend']['start_value']:.2f} → {trends['quick_ratio_trend']['end_value']:.2f})
- Net Working Capital: {trends['nwc_trend']['direction']} ({trends['nwc_trend']['start_value']} → {trends['nwc_trend']['end_value']})
- CFO: {trends['cfo_trend']['direction']} ({trends['cfo_trend']['start_value']} → {trends['cfo_trend']['end_value']})
- CFO Margin: {trends['cfo_margin_trend']['direction']}
- Liquidity Trajectory: {trends['liquidity_trajectory'].upper()}
- Key Signals: {', '.join(signals) if signals else 'None'}
""".strip()
    
    return trends


def transform_for_liquidity_analysis(raw_data: dict) -> dict:
    """
    Main entry point for liquidity analysis transformation.
    
    Input: {"company": "XXX", "financial_data": {"financial_years": [...]}}
    Output: {"company": "XXX", "metrics": {...}, "trends": {...}, "liquidity_trends": {...}}
    """
    company = raw_data.get('company', 'UNKNOWN')
    years_data = raw_data.get('financial_data', {}).get('financial_years', [])
    
    if not years_data:
        raise ValueError("No financial years data found in input")
    
    # Sort by year
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    latest_year = sorted_years[-1]
    
    # Compute metrics for latest year
    latest_metrics = compute_liquidity_metrics(latest_year)
    
    # Compute liquidity trends
    liquidity_trends = compute_liquidity_trends(years_data)
    
    # Build output
    output = {
        'company': company,
        'analysis_type': 'liquidity',
        'metrics': {
            str(latest_year['year']): latest_metrics
        },
        'liquidity_trends': liquidity_trends,
    }
    
    return output
