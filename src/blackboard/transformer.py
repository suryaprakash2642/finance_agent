"""
Financial Metrics Transformer

Transforms raw financial statement data from input_json.txt into
computed metrics and trends required by the blackboard pipeline.
"""

import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass


@dataclass
class YearData:
    """Helper to hold yearly financial data."""
    year: int
    data: Dict[str, Any]


def load_raw_data(filepath: str) -> dict:
    """Load raw financial data from JSON file."""
    with open(filepath, 'r') as f:
        return json.load(f)


def safe_divide(numerator: float, denominator: float, default: float = 0.0) -> float:
    """Safe division with default value for zero denominator."""
    if denominator == 0 or denominator is None:
        return default
    return numerator / denominator


def parse_percentage(value: Any) -> float:
    """Parse percentage string like '19%' to float 0.19."""
    if isinstance(value, str) and value.endswith('%'):
        return float(value.rstrip('%')) / 100
    return float(value) if value is not None else 0.0


def compute_yoy_change(current: float, previous: float) -> Optional[float]:
    """Compute year-over-year percentage change."""
    if previous == 0 or previous is None:
        return None
    return ((current - previous) / abs(previous)) * 100


def compute_metrics_for_year(year_data: Dict[str, Any], prev_year_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Compute comprehensive financial metrics for debt analysis.
    
    Categories:
    - Debt Size & Structure
    - Leverage Ratios
    - Debt Serviceability
    - Liquidity & Working Capital
    - Funding & Refinancing
    - Asset Coverage & Quality
    - Related Party Transactions
    """
    
    # ============================================================================
    # EXTRACT BASE VALUES
    # ============================================================================
    
    # Debt components
    borrowings = year_data.get('borrowings', 0)
    lease_liabilities = year_data.get('lease_liabilities', 0)
    short_term_debt = year_data.get('short_term_debt', 0)
    long_term_debt = year_data.get('long_term_debt', 0)
    
    # Equity & Assets
    equity = year_data.get('total_equity', 0) + year_data.get('reserves', 0)
    total_assets = year_data.get('total_assets', 0)
    fixed_assets = year_data.get('fixed_assets', 0)
    intangible_assets = year_data.get('intangible_assets', 0)
    
    # P&L components
    revenue = year_data.get('revenue', 0)
    operating_profit = year_data.get('operating_profit', 0)  # EBIT
    net_profit = year_data.get('net_profit', 0)
    interest_expense = year_data.get('interest', 0)
    depreciation = year_data.get('depreciation', 0)
    ebitda = operating_profit + depreciation
    
    # Working Capital components
    cash = year_data.get('cash_equivalents', 0)
    receivables = year_data.get('trade_receivables', 0)
    inventory = year_data.get('inventories', 0)
    payables = year_data.get('trade_payables', 0)
    loans_advances = year_data.get('loans_n_advances', 0)
    advance_from_customers = year_data.get('advance_from_customers', 0)
    
    # Cash Flow Statement
    ocf = year_data.get('cash_from_operating_activity', 0)
    capex = abs(year_data.get('fixed_assets_purchased', 0))
    interest_paid = abs(year_data.get('interest_paid_fin', 0))
    proceeds_from_borrowings = year_data.get('proceeds_from_borrowings', 0)
    repayment_of_borrowings = abs(year_data.get('repayment_of_borrowings', 0))
    working_capital_changes = year_data.get('working_capital_changes', 0)
    
    # Related Party Transactions
    rpt_sales = year_data.get('related_party_sales', 0)
    rpt_receivables = year_data.get('related_party_receivables', 0)
    
    # Derived values
    current_assets = cash + receivables + inventory + loans_advances
    current_liabilities = payables + advance_from_customers + short_term_debt
    fcf = ocf - capex
    
    # ============================================================================
    # COMPUTE METRICS
    # ============================================================================
    
    metrics = {
        # Meta
        'year': year_data.get('year'),
        
        # ========================================================================
        # DEBT SIZE & STRUCTURE
        # ========================================================================
        'borrowings': borrowings,
        'lease_liabilities': lease_liabilities,
        'total_debt': borrowings + lease_liabilities,
        'net_debt': (borrowings + lease_liabilities) - cash,
        'short_term_debt': short_term_debt,
        'long_term_debt': long_term_debt,
        'st_debt_share': safe_divide(short_term_debt, borrowings),
        'lease_share': safe_divide(lease_liabilities, borrowings + lease_liabilities),
        
        # ========================================================================
        # LEVERAGE RATIOS
        # ========================================================================
        'debt_to_equity': safe_divide(borrowings, equity),
        'total_debt_to_equity': safe_divide(borrowings + lease_liabilities, equity),
        'net_debt_to_equity': safe_divide((borrowings + lease_liabilities) - cash, equity),
        'debt_to_assets': safe_divide(borrowings, total_assets),
        'net_debt_to_assets': safe_divide((borrowings + lease_liabilities) - cash, total_assets),
        'debt_to_ebitda': safe_divide(borrowings, ebitda),
        'total_debt_to_ebitda': safe_divide(borrowings + lease_liabilities, ebitda),
        'net_debt_to_ebitda': safe_divide((borrowings + lease_liabilities) - cash, ebitda),
        
        # ========================================================================
        # DEBT SERVICEABILITY
        # ========================================================================
        'interest_expense': interest_expense,
        'interest_coverage': safe_divide(operating_profit, interest_expense),
        'interest_to_revenue': safe_divide(interest_expense, revenue),
        'interest_to_operating_profit': safe_divide(interest_expense, operating_profit),
        'operating_cash_flow': ocf,
        'ocf_to_debt': safe_divide(ocf, borrowings),
        'ocf_to_total_debt': safe_divide(ocf, borrowings + lease_liabilities),
        'interest_cash_coverage': safe_divide(ocf, interest_paid) if interest_paid > 0 else 999,
        
        # ========================================================================
        # LIQUIDITY & WORKING CAPITAL (Debt-Relevant)
        # ========================================================================
        'cash': cash,
        'cash_to_st_debt': safe_divide(cash, short_term_debt),
        'trade_receivables': receivables,
        'trade_payables': payables,
        'inventories': inventory,
        'net_working_capital': current_assets - current_liabilities,
        'nwc_to_revenue': safe_divide(current_assets - current_liabilities, revenue),
        'current_ratio': safe_divide(current_assets, current_liabilities),
        'quick_ratio': safe_divide(current_assets - inventory, current_liabilities),
        
        # ========================================================================
        # FUNDING & REFINANCING
        # ========================================================================
        'proceeds_from_borrowings': proceeds_from_borrowings,
        'repayment_of_borrowings': repayment_of_borrowings,
        'net_borrowing': proceeds_from_borrowings - repayment_of_borrowings,
        'refinancing_ratio': safe_divide(proceeds_from_borrowings, repayment_of_borrowings),
        
        # ========================================================================
        # ASSET COVERAGE & QUALITY
        # ========================================================================
        'fixed_assets': fixed_assets,
        'fixed_assets_to_debt': safe_divide(fixed_assets, borrowings),
        'intangible_assets': intangible_assets,
        'intangibles_to_total_assets': safe_divide(intangible_assets, total_assets),
        
        # ========================================================================
        # RELATED PARTY (Debt Risk Signals)
        # ========================================================================
        'related_party_sales': rpt_sales,
        'related_party_receivables': rpt_receivables,
        'rpt_receivables_to_trade_receivables': safe_divide(rpt_receivables, receivables),
        
        # ========================================================================
        # ADDITIONAL CONTEXT METRICS
        # ========================================================================
        'revenue': revenue,
        'ebitda': ebitda,
        'ebit': operating_profit,
        'net_profit': net_profit,
        'equity': equity,
        'total_assets': total_assets,
        'free_cash_flow': fcf,
        'capex': capex,
        'roe': safe_divide(net_profit, equity),
        'roa': safe_divide(net_profit, total_assets),
        'operating_margin': safe_divide(operating_profit, revenue),
        'net_margin': safe_divide(net_profit, revenue),
        'ebitda_margin': safe_divide(ebitda, revenue),
        'fcf_to_debt': safe_divide(fcf, borrowings),
        'working_capital_changes': working_capital_changes,
    }
    
    return metrics


def compute_trends(years_data: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """
    Compute year-over-year trends for all years.
    """
    trends = {}
    
    # Sort by year
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    
    for i, year_data in enumerate(sorted_years):
        year = year_data['year']
        prev_data = sorted_years[i - 1] if i > 0 else None
        
        year_trends = {
            'year': year,
        }
        
        # Compute YoY changes for key metrics
        metrics_to_track = [
            'short_term_debt', 'long_term_debt', 'borrowings',
            'interest', 'cash_equivalents', 'trade_receivables',
            'inventories', 'cash_from_operating_activity',
            'trade_payables', 'revenue', 'net_profit',
            'operating_profit', 'total_assets', 'intangible_assets',
            'fixed_assets_purchased'
        ]
        
        for metric in metrics_to_track:
            current_val = year_data.get(metric, 0)
            year_trends[metric] = current_val
            
            if prev_data:
                prev_val = prev_data.get(metric, 0)
                yoy = compute_yoy_change(current_val, prev_val)
                year_trends[f'{metric}_yoy'] = yoy
        
        # Compute derived ratios with YoY
        equity = year_data.get('total_equity', 0) + year_data.get('reserves', 0)
        ebitda = year_data.get('operating_profit', 0) + year_data.get('depreciation', 0)
        
        year_trends['debt_to_equity'] = safe_divide(year_data.get('borrowings', 0), equity)
        year_trends['debt_to_ebitda'] = safe_divide(year_data.get('borrowings', 0), ebitda)
        year_trends['interest_coverage'] = safe_divide(year_data.get('operating_profit', 0), year_data.get('interest', 1))
        
        # Current ratio
        cash = year_data.get('cash_equivalents', 0)
        receivables = year_data.get('trade_receivables', 0)
        inventory = year_data.get('inventories', 0)
        current_assets = cash + receivables + inventory
        current_liabilities = year_data.get('trade_payables', 0) + year_data.get('short_term_debt', 0)
        year_trends['current_ratio'] = safe_divide(current_assets, current_liabilities)
        
        if prev_data:
            prev_equity = prev_data.get('total_equity', 0) + prev_data.get('reserves', 0)
            prev_ebitda = prev_data.get('operating_profit', 0) + prev_data.get('depreciation', 0)
            prev_ca = prev_data.get('cash_equivalents', 0) + prev_data.get('trade_receivables', 0) + prev_data.get('inventories', 0)
            prev_cl = prev_data.get('trade_payables', 0) + prev_data.get('short_term_debt', 0)
            
            year_trends['current_ratio_yoy'] = compute_yoy_change(
                year_trends['current_ratio'], 
                safe_divide(prev_ca, prev_cl)
            )
        
        trends[str(year)] = year_trends
    
    return trends


def compute_cagr(values: List[float], years: int) -> Optional[float]:
    """Compute Compound Annual Growth Rate."""
    if len(values) < 2 or values[0] <= 0 or years == 0:
        return None
    return ((values[-1] / values[0]) ** (1 / years) - 1) * 100


def compute_debt_trends(years_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compute comprehensive debt trend analysis for financial agent.
    
    Returns signals and summaries that help the LLM understand:
    - Direction of change (improving/worsening/stable)
    - Magnitude of change
    - Multi-year patterns
    - Risk trajectory
    """
    if len(years_data) < 2:
        return {"insufficient_data": True, "years_available": len(years_data)}
    
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    num_years = len(sorted_years)
    
    trends = {
        "analysis_period": {
            "start_year": sorted_years[0]['year'],
            "end_year": sorted_years[-1]['year'],
            "num_years": num_years,
        },
        "debt_trends": {},
        "leverage_trends": {},
        "coverage_trends": {},
        "liquidity_trends": {},
        "cash_flow_trends": {},
        "funding_trends": {},
        "asset_coverage_trends": {},
        "rpt_trends": {},
        "trend_signals": [],
        "risk_trajectory": "stable",
    }
    
    # ============================================================================
    # EXTRACT TIME SERIES DATA
    # ============================================================================
    
    # Debt components
    borrowings_series = [y.get('borrowings', 0) for y in sorted_years]
    lease_series = [y.get('lease_liabilities', 0) for y in sorted_years]
    total_debt_series = [y.get('borrowings', 0) + y.get('lease_liabilities', 0) for y in sorted_years]
    st_debt_series = [y.get('short_term_debt', 0) for y in sorted_years]
    
    # Financial metrics
    interest_series = [y.get('interest', 0) for y in sorted_years]
    ebitda_series = [y.get('operating_profit', 0) + y.get('depreciation', 0) for y in sorted_years]
    ocf_series = [y.get('cash_from_operating_activity', 0) for y in sorted_years]
    cash_series = [y.get('cash_equivalents', 0) for y in sorted_years]
    equity_series = [y.get('total_equity', 0) + y.get('reserves', 0) for y in sorted_years]
    
    # Funding
    proceeds_series = [y.get('proceeds_from_borrowings', 0) for y in sorted_years]
    repayment_series = [abs(y.get('repayment_of_borrowings', 0)) for y in sorted_years]
    net_borrowing_series = [p - r for p, r in zip(proceeds_series, repayment_series)]
    
    # Working capital
    nwc_series = []
    for y in sorted_years:
        cash = y.get('cash_equivalents', 0)
        recv = y.get('trade_receivables', 0)
        inv = y.get('inventories', 0)
        loans_adv = y.get('loans_n_advances', 0)
        pay = y.get('trade_payables', 0)
        adv_cust = y.get('advance_from_customers', 0)
        st_debt = y.get('short_term_debt', 0)
        ca = cash + recv + inv + loans_adv
        cl = pay + adv_cust + st_debt
        nwc_series.append(ca - cl)
    
    # Asset coverage
    fixed_assets_series = [y.get('fixed_assets', 0) for y in sorted_years]
    intangibles_series = [y.get('intangible_assets', 0) for y in sorted_years]
    
    # RPT
    rpt_recv_series = [y.get('related_party_receivables', 0) for y in sorted_years]
    trade_recv_series = [y.get('trade_receivables', 0) for y in sorted_years]
    
    # ============================================================================
    # CALCULATE RATIO TRENDS
    # ============================================================================
    
    # Leverage ratios
    de_ratio_series = [safe_divide(d, e) for d, e in zip(borrowings_series, equity_series)]
    total_de_ratio_series = [safe_divide(td, e) for td, e in zip(total_debt_series, equity_series)]
    net_debt_ebitda_series = [safe_divide(td - c, eb) for td, c, eb in zip(total_debt_series, cash_series, ebitda_series)]
    
    # Coverage ratios
    coverage_series = [safe_divide(eb, i) if i > 0 else 999 for eb, i in zip(ebitda_series, interest_series)]
    
    # Cash flow ratios
    ocf_to_debt_series = [safe_divide(o, b) for o, b in zip(ocf_series, borrowings_series)]
    cash_to_st_debt_series = [safe_divide(c, st) for c, st in zip(cash_series, st_debt_series)]
    
    # Asset coverage
    fixed_to_debt_series = [safe_divide(f, b) for f, b in zip(fixed_assets_series, borrowings_series)]
    
    # ============================================================================
    # DEBT GROWTH TREND
    # ============================================================================
    
    debt_cagr = compute_cagr(borrowings_series, num_years - 1)
    total_debt_cagr = compute_cagr(total_debt_series, num_years - 1)
    lease_cagr = compute_cagr(lease_series, num_years - 1) if lease_series[0] > 0 else 0
    
    debt_yoy_changes = []
    for i in range(1, len(borrowings_series)):
        yoy = compute_yoy_change(borrowings_series[i], borrowings_series[i-1])
        if yoy is not None:
            debt_yoy_changes.append(yoy)
    
    trends["debt_trends"] = {
        "borrowings_start": borrowings_series[0],
        "borrowings_end": borrowings_series[-1],
        "borrowings_cagr": round(debt_cagr, 2) if debt_cagr else 0,
        "total_debt_cagr": round(total_debt_cagr, 2) if total_debt_cagr else 0,
        "lease_cagr": round(lease_cagr, 2),
        "yoy_changes": [round(y, 2) for y in debt_yoy_changes],
        "avg_yoy_growth": round(sum(debt_yoy_changes) / len(debt_yoy_changes), 2) if debt_yoy_changes else 0,
        "direction": "increasing" if total_debt_series[-1] > total_debt_series[0] * 1.05 else "decreasing" if total_debt_series[-1] < total_debt_series[0] * 0.95 else "stable",
        "net_debt_change": total_debt_series[-1] - total_debt_series[0],
    }
    
    # ============================================================================
    # LEVERAGE TREND
    # ============================================================================
    
    trends["leverage_trends"] = {
        "start_de_ratio": round(de_ratio_series[0], 2),
        "end_de_ratio": round(de_ratio_series[-1], 2),
        "start_total_de": round(total_de_ratio_series[0], 2),
        "end_total_de": round(total_de_ratio_series[-1], 2),
        "net_debt_ebitda_start": round(net_debt_ebitda_series[0], 2),
        "net_debt_ebitda_end": round(net_debt_ebitda_series[-1], 2),
        "direction": "deleveraging" if total_de_ratio_series[-1] < total_de_ratio_series[0] * 0.9 else "leveraging_up" if total_de_ratio_series[-1] > total_de_ratio_series[0] * 1.1 else "stable",
        "series": [round(r, 2) for r in total_de_ratio_series],
    }
    
    # ============================================================================
    # COVERAGE TREND
    # ============================================================================
    
    coverage_filtered = [c for c in coverage_series if c < 900]
    if coverage_filtered:
        trends["coverage_trends"] = {
            "start_coverage": round(coverage_series[0], 2) if coverage_series[0] < 900 else "N/A",
            "end_coverage": round(coverage_series[-1], 2) if coverage_series[-1] < 900 else "N/A",
            "direction": "improving" if coverage_series[-1] > coverage_series[0] * 1.1 else "deteriorating" if coverage_series[-1] < coverage_series[0] * 0.9 else "stable",
            "series": [round(c, 2) if c < 900 else "N/A" for c in coverage_series],
        }
    
    # ============================================================================
    # CASH FLOW TREND
    # ============================================================================
    
    trends["cash_flow_trends"] = {
        "ocf_series": ocf_series,
        "ocf_to_debt_series": [round(r, 4) for r in ocf_to_debt_series],
        "ocf_trend": "improving" if ocf_series[-1] > ocf_series[0] else "deteriorating" if ocf_series[-1] < ocf_series[0] else "stable",
        "debt_service_capacity": "adequate" if ocf_to_debt_series[-1] > 0.15 else "marginal" if ocf_to_debt_series[-1] > 0 else "inadequate",
    }
    
    # ============================================================================
    # LIQUIDITY TREND
    # ============================================================================
    
    current_ratio_series = []
    for y in sorted_years:
        cash = y.get('cash_equivalents', 0)
        recv = y.get('trade_receivables', 0)
        inv = y.get('inventories', 0)
        loans_adv = y.get('loans_n_advances', 0)
        ca = cash + recv + inv + loans_adv
        pay = y.get('trade_payables', 0)
        adv_cust = y.get('advance_from_customers', 0)
        st_debt = y.get('short_term_debt', 0)
        cl = pay + adv_cust + st_debt
        current_ratio_series.append(safe_divide(ca, cl))
    
    trends["liquidity_trends"] = {
        "current_ratio_series": [round(r, 2) for r in current_ratio_series],
        "cash_to_st_debt_start": round(cash_to_st_debt_series[0], 2),
        "cash_to_st_debt_end": round(cash_to_st_debt_series[-1], 2),
        "nwc_start": round(nwc_series[0], 0),
        "nwc_end": round(nwc_series[-1], 0),
        "direction": "improving" if current_ratio_series[-1] > current_ratio_series[0] * 1.1 else "deteriorating" if current_ratio_series[-1] < current_ratio_series[0] * 0.9 else "stable",
        "liquidity_position": "strong" if current_ratio_series[-1] > 1.5 else "adequate" if current_ratio_series[-1] > 1.0 else "weak",
    }
    
    # ============================================================================
    # FUNDING TREND
    # ============================================================================
    
    trends["funding_trends"] = {
        "total_proceeds": sum(proceeds_series),
        "total_repayments": sum(repayment_series),
        "net_borrowing_series": net_borrowing_series,
        "avg_net_borrowing": round(sum(net_borrowing_series) / len(net_borrowing_series), 0),
        "refinancing_trend": "increasing" if net_borrowing_series[-1] > 0 else "repaying" if net_borrowing_series[-1] < 0 else "neutral",
    }
    
    # ============================================================================
    # ASSET COVERAGE TREND
    # ============================================================================
    
    trends["asset_coverage_trends"] = {
        "fixed_to_debt_start": round(fixed_to_debt_series[0], 2),
        "fixed_to_debt_end": round(fixed_to_debt_series[-1], 2),
        "fixed_assets_trend": "increasing" if fixed_assets_series[-1] > fixed_assets_series[0] else "decreasing",
        "intangibles_start": round(intangibles_series[0], 0),
        "intangibles_end": round(intangibles_series[-1], 0),
    }
    
    # ============================================================================
    # RPT TREND
    # ============================================================================
    
    rpt_ratio_series = [safe_divide(rpt, tr) for rpt, tr in zip(rpt_recv_series, trade_recv_series)]
    trends["rpt_trends"] = {
        "rpt_receivables_start": round(rpt_recv_series[0], 2),
        "rpt_receivables_end": round(rpt_recv_series[-1], 2),
        "rpt_ratio_start": round(rpt_ratio_series[0], 4),
        "rpt_ratio_end": round(rpt_ratio_series[-1], 4),
        "trend": "increasing" if rpt_ratio_series[-1] > rpt_ratio_series[0] * 1.1 else "stable",
    }
    
    # ============================================================================
    # GENERATE TREND SIGNALS FOR LLM
    # ============================================================================
    
    signals = []
    
    # Debt growth signals
    if trends["debt_trends"]["total_debt_cagr"] > 25:
        signals.append("RAPID_DEBT_GROWTH: Total debt CAGR >25% - aggressive leverage increase")
    elif trends["debt_trends"]["total_debt_cagr"] > 15:
        signals.append("ELEVATED_DEBT_GROWTH: Total debt CAGR 15-25% - above-average leverage increase")
    elif trends["debt_trends"]["total_debt_cagr"] < -10:
        signals.append("DELEVERAGING: Debt declining >10% annually - positive trajectory")
    
    # Lease growth signal
    if trends["debt_trends"]["lease_cagr"] > 20:
        signals.append("LEASE_EXPANSION: Lease liabilities growing >20% CAGR")
    
    # Leverage direction signals
    if trends["leverage_trends"]["direction"] == "leveraging_up":
        signals.append("LEVERAGE_INCREASING: D/E ratio trending upward")
    elif trends["leverage_trends"]["direction"] == "deleveraging":
        signals.append("DELEVERAGING_TREND: D/E ratio improving over time")
    
    # Coverage trend signals
    if trends.get("coverage_trends", {}).get("direction") == "deteriorating":
        signals.append("COVERAGE_DETERIORATING: Interest coverage declining - debt service risk")
    elif trends.get("coverage_trends", {}).get("direction") == "improving":
        signals.append("COVERAGE_IMPROVING: Interest coverage strengthening")
    
    # Cash flow signals
    if trends["cash_flow_trends"]["debt_service_capacity"] == "inadequate":
        signals.append("CASH_FLOW_STRESS: OCF insufficient to service debt")
    elif trends["cash_flow_trends"]["ocf_trend"] == "deteriorating":
        signals.append("OCF_DECLINING: Operating cash flow trending downward")
    
    # Liquidity signals
    if trends["liquidity_trends"]["liquidity_position"] == "weak":
        signals.append("LIQUIDITY_RISK: Current ratio below 1.0 - short-term stress")
    elif trends["liquidity_trends"]["direction"] == "deteriorating":
        signals.append("LIQUIDITY_DECLINING: Current ratio trending downward")
    
    # Funding signals
    if trends["funding_trends"]["refinancing_trend"] == "increasing":
        signals.append("NET_BORROWING: Company is net borrower - debt accumulation")
    
    # RPT signals
    if trends["rpt_trends"]["trend"] == "increasing":
        signals.append("RPT_INCREASING: Related party receivables growing - collection risk")
    
    trends["trend_signals"] = signals
    
    # ============================================================================
    # DETERMINE OVERALL RISK TRAJECTORY
    # ============================================================================
    
    risk_score = 0
    if trends["debt_trends"]["direction"] == "increasing":
        risk_score += 1
    if trends["leverage_trends"]["direction"] == "leveraging_up":
        risk_score += 1
    if trends.get("coverage_trends", {}).get("direction") == "deteriorating":
        risk_score += 2
    if trends["cash_flow_trends"]["debt_service_capacity"] == "inadequate":
        risk_score += 2
    if trends["liquidity_trends"]["direction"] == "deteriorating":
        risk_score += 1
    if trends["funding_trends"]["refinancing_trend"] == "increasing":
        risk_score += 1
    
    if risk_score >= 5:
        trends["risk_trajectory"] = "worsening_significantly"
    elif risk_score >= 3:
        trends["risk_trajectory"] = "worsening"
    elif risk_score <= -2:
        trends["risk_trajectory"] = "improving"
    else:
        trends["risk_trajectory"] = "stable"
    
    # ============================================================================
    # CREATE SUMMARY FOR LLM CONSUMPTION
    # ============================================================================
    
    trends["llm_summary"] = f"""
Debt Trend Analysis ({trends['analysis_period']['start_year']}-{trends['analysis_period']['end_year']}):
- Borrowings Growth: {trends['debt_trends']['direction']} ({trends['debt_trends']['borrowings_cagr']:.1f}% CAGR)
- Total Debt (incl. Leases): {trends['debt_trends']['total_debt_cagr']:.1f}% CAGR
- Leverage: {trends['leverage_trends']['direction']} (Total D/E: {trends['leverage_trends']['start_total_de']:.2f} → {trends['leverage_trends']['end_total_de']:.2f})
- Net Debt/EBITDA: {trends['leverage_trends']['net_debt_ebitda_start']:.2f}x → {trends['leverage_trends']['net_debt_ebitda_end']:.2f}x
- Coverage: {trends.get('coverage_trends', {}).get('direction', 'N/A')}
- Cash Flow Capacity: {trends['cash_flow_trends']['debt_service_capacity']}
- Liquidity: {trends['liquidity_trends']['direction']} ({trends['liquidity_trends']['liquidity_position']})
- Funding: {trends['funding_trends']['refinancing_trend']} (Avg Net Borrowing: {trends['funding_trends']['avg_net_borrowing']:.0f})
- Risk Trajectory: {trends['risk_trajectory'].upper()}
- Key Signals: {', '.join(signals) if signals else 'None'}
""".strip()
    
    return trends


def transform_input_to_pipeline_format(raw_data: dict) -> dict:
    """
    Transform raw financial data to the format expected by run_pipeline.py.
    
    Input: {"company": "BBOX", "financial_data": {"financial_years": [...]}}
    Output: {"company": "BBOX", "metrics": {...}, "trends": {...}, "debt_trends": {...}}
    """
    
    company = raw_data.get('company', 'UNKNOWN')
    years_data = raw_data.get('financial_data', {}).get('financial_years', [])
    
    if not years_data:
        raise ValueError("No financial years data found in input")
    
    # Sort by year
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    latest_year = sorted_years[-1]
    
    # Compute metrics for latest year
    latest_metrics = compute_metrics_for_year(latest_year)
    
    # Compute CAGRs across years
    num_years = len(sorted_years) - 1
    if num_years > 0:
        ebitda_values = [y.get('operating_profit', 0) + y.get('depreciation', 0) for y in sorted_years]
        debt_values = [y.get('borrowings', 0) for y in sorted_years]
        interest_values = [y.get('interest', 0) for y in sorted_years]
        revenue_values = [y.get('revenue', 0) for y in sorted_years]
        
        latest_metrics['ebitda_cagr'] = compute_cagr(ebitda_values, num_years)
        latest_metrics['debt_cagr'] = compute_cagr(debt_values, num_years)
        latest_metrics['finance_cost_cagr'] = compute_cagr(interest_values, num_years)
        latest_metrics['revenue_cagr'] = compute_cagr(revenue_values, num_years)
    
    # Compute trends for all years (basic YoY)
    trends = compute_trends(years_data)
    
    # Compute debt-specific trend analysis (enhanced for LLM)
    debt_trends = compute_debt_trends(years_data)
    
    # Build output in expected format
    output = {
        'company': company,
        'metrics': {
            str(latest_year['year']): latest_metrics
        },
        'trends': trends,
        'debt_trends': debt_trends,  # New: Enhanced debt trend analysis
    }
    
    return output


def main():
    """CLI for testing the transformer."""
    import sys
    
    input_file = sys.argv[1] if len(sys.argv) > 1 else 'input_json.txt'
    output_file = sys.argv[2] if len(sys.argv) > 2 else 'deterministic_op.json'
    
    print(f"📂 Loading raw data from {input_file}...")
    raw_data = load_raw_data(input_file)
    print(f"✅ Loaded data for company: {raw_data.get('company', 'UNKNOWN')}")
    
    print(f"\n🔄 Transforming to pipeline format...")
    transformed = transform_input_to_pipeline_format(raw_data)
    
    print(f"\n📊 Computed Metrics (Latest Year):")
    latest_year = list(transformed['metrics'].keys())[0]
    metrics = transformed['metrics'][latest_year]
    
    key_metrics = [
        'debt_to_equity', 'interest_coverage', 'current_ratio', 'quick_ratio',
        'debt_to_ebitda', 'ocf_to_debt', 'roe', 'operating_margin'
    ]
    for m in key_metrics:
        print(f"  - {m}: {metrics.get(m, 'N/A'):.4f}" if isinstance(metrics.get(m), (int, float)) else f"  - {m}: N/A")
    
    print(f"\n💾 Saving to {output_file}...")
    with open(output_file, 'w') as f:
        json.dump(transformed, f, indent=2)
    
    print(f"✅ Transformation complete!")
    
    return transformed


if __name__ == "__main__":
    main()
