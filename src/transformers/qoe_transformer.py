"""
QoE (Quality of Earnings) Analyst Transformer

Computes metrics and trends specific to earnings quality analysis:
- Profit Quality (revenue, margins, profitability)
- Cash vs Profit Alignment (CFO ratios, accrual gap)
- Accruals & Earnings Sustainability
- Recurring vs Non-Recurring Earnings
- Expense Quality
- Tax Quality
- Related Party Impact
- Capital Intensity Impact
"""

from typing import Dict, List, Any, Optional
from .base_transformer import safe_divide, compute_cagr, compute_yoy_change, get_trend_direction, compute_series_trend


def compute_qoe_metrics(year_data: Dict[str, Any], prev_year_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Compute comprehensive Quality of Earnings metrics for a single year.
    
    Categories:
    - Profit Quality
    - Cash vs Profit Alignment  
    - Accruals & Earnings Sustainability
    - Recurring vs Non-Recurring Earnings
    - Expense Quality
    - Tax Quality
    - Related Party Impact
    - Capital Intensity Impact
    """
    
    # ============================================================================
    # EXTRACT BASE VALUES
    # ============================================================================
    
    # Income Statement
    revenue = year_data.get('revenue', 0)
    operating_profit = year_data.get('operating_profit', 0)  # EBIT
    depreciation = year_data.get('depreciation', 0)
    net_profit = year_data.get('net_profit', 0)
    pbt = year_data.get('profit_before_tax', net_profit)  # Fallback to net profit
    other_income = year_data.get('other_income', 0)
    interest = year_data.get('interest', 0)
    tax = year_data.get('tax', 0)
    
    # Expenses
    employee_cost = year_data.get('employee_cost', 0)
    material_cost = year_data.get('material_cost', 0)
    manufacturing_cost = year_data.get('manufacturing_cost', 0)
    total_expenses = year_data.get('total_expenses', 0)
    
    # Balance Sheet
    total_assets = year_data.get('total_assets', 0)
    receivables = year_data.get('trade_receivables', 0)
    inventories = year_data.get('inventories', 0)
    fixed_assets = year_data.get('fixed_assets', 0)
    
    # Cash Flow
    ocf = year_data.get('cash_from_operating_activity', 0)
    wc_changes = year_data.get('working_capital_changes', 0)
    capex = abs(year_data.get('fixed_assets_purchased', 0))
    tax_paid = abs(year_data.get('tax_paid', 0))
    
    # Related Party
    rpt_sales = year_data.get('related_party_sales', 0)
    rpt_receivables = year_data.get('related_party_receivables', 0)
    
    # Derived Values
    ebitda = operating_profit + depreciation
    
    # Previous year values for growth calculations
    prev_revenue = prev_year_data.get('revenue', revenue) if prev_year_data else revenue
    prev_receivables = prev_year_data.get('trade_receivables', receivables) if prev_year_data else receivables
    prev_inventory = prev_year_data.get('inventories', inventories) if prev_year_data else inventories
    prev_other_income = prev_year_data.get('other_income', other_income) if prev_year_data else other_income
    
    # ============================================================================
    # COMPUTE METRICS
    # ============================================================================
    
    metrics = {
        # Meta
        'year': year_data.get('year'),
        
        # ========================================================================
        # PROFIT QUALITY
        # ========================================================================
        'revenue': revenue,
        'revenue_growth': compute_yoy_change(revenue, prev_revenue) if prev_year_data else 0,
        'operating_profit': operating_profit,
        'ebitda': ebitda,
        'net_profit': net_profit,
        'pbt': pbt,
        'operating_margin': safe_divide(operating_profit, revenue),
        'ebitda_margin': safe_divide(ebitda, revenue),
        'net_profit_margin': safe_divide(net_profit, revenue),
        
        # ========================================================================
        # CASH VS PROFIT ALIGNMENT
        # ========================================================================
        'cfo': ocf,
        'cfo_to_net_profit': safe_divide(ocf, net_profit) if net_profit != 0 else 999,
        'cfo_to_ebit': safe_divide(ocf, operating_profit) if operating_profit != 0 else 999,
        'cfo_to_ebitda': safe_divide(ocf, ebitda) if ebitda != 0 else 999,
        'accrual_gap': operating_profit - ocf,  # EBIT - CFO
        
        # ========================================================================
        # ACCRUALS & EARNINGS SUSTAINABILITY
        # ========================================================================
        'working_capital_changes': wc_changes,
        'accruals_ratio': safe_divide(net_profit - ocf, total_assets),  # (NP - CFO) / Total Assets
        'revenue_receivables_gap': (compute_yoy_change(revenue, prev_revenue) or 0) - (compute_yoy_change(receivables, prev_receivables) or 0) if prev_year_data else 0,
        'inventory_revenue_gap': (compute_yoy_change(inventories, prev_inventory) or 0) - (compute_yoy_change(revenue, prev_revenue) or 0) if prev_year_data else 0,
        
        # ========================================================================
        # RECURRING VS NON-RECURRING EARNINGS
        # ========================================================================
        'other_income': other_income,
        'other_income_to_pbt': safe_divide(other_income, pbt) if pbt > 0 else 0,
        'non_operating_income_share': safe_divide(other_income, operating_profit + other_income) if (operating_profit + other_income) > 0 else 0,
        'other_income_volatility': abs(compute_yoy_change(other_income, prev_other_income) or 0) if prev_year_data else 0,
        
        # ========================================================================
        # EXPENSE QUALITY
        # ========================================================================
        'total_expenses': total_expenses,
        'expense_to_revenue': safe_divide(total_expenses, revenue),
        'employee_cost_pct': safe_divide(employee_cost, revenue),
        'material_cost_pct': safe_divide(material_cost, revenue),
        'manufacturing_cost_pct': safe_divide(manufacturing_cost, revenue),
        
        # ========================================================================
        # TAX QUALITY
        # ========================================================================
        'effective_tax_rate': safe_divide(tax, pbt) if pbt > 0 else 0,
        'cash_taxes_paid': tax_paid,
        'cash_tax_to_pbt': safe_divide(tax_paid, pbt) if pbt > 0 else 0,
        
        # ========================================================================
        # RELATED PARTY IMPACT
        # ========================================================================
        'rpt_sales': rpt_sales,
        'rpt_sales_to_revenue': safe_divide(rpt_sales, revenue),
        'rpt_receivables': rpt_receivables,
        'rpt_receivables_to_trade': safe_divide(rpt_receivables, receivables),
        
        # ========================================================================
        # CAPITAL INTENSITY IMPACT
        # ========================================================================
        'capex': capex,
        'capex_to_ebitda': safe_divide(capex, ebitda),
        'capex_to_cfo': safe_divide(capex, ocf) if ocf > 0 else 999,
    }
    
    return metrics


def compute_qoe_trends(years_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compute comprehensive QoE trend analysis.
    
    Tracks 13 key trends for earnings quality assessment.
    """
    if len(years_data) < 2:
        return {"insufficient_data": True, "years_available": len(years_data)}
    
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    num_years = len(sorted_years)
    
    # ============================================================================
    # EXTRACT TIME SERIES
    # ============================================================================
    
    revenue_series = [y.get('revenue', 0) for y in sorted_years]
    op_profit_series = [y.get('operating_profit', 0) for y in sorted_years]
    net_profit_series = [y.get('net_profit', 0) for y in sorted_years]
    ocf_series = [y.get('cash_from_operating_activity', 0) for y in sorted_years]
    other_income_series = [y.get('other_income', 0) for y in sorted_years]
    total_assets_series = [y.get('total_assets', 0) for y in sorted_years]
    depreciation_series = [y.get('depreciation', 0) for y in sorted_years]
    capex_series = [abs(y.get('fixed_assets_purchased', 0)) for y in sorted_years]
    rpt_sales_series = [y.get('related_party_sales', 0) for y in sorted_years]
    total_expenses_series = [y.get('total_expenses', 0) for y in sorted_years]
    tax_series = [y.get('tax', 0) for y in sorted_years]
    pbt_series = [y.get('profit_before_tax', y.get('net_profit', 0)) for y in sorted_years]
    wc_changes_series = [y.get('working_capital_changes', 0) for y in sorted_years]
    
    # Compute derived series
    ebitda_series = [op + dep for op, dep in zip(op_profit_series, depreciation_series)]
    ebit_margin_series = [safe_divide(op, rev) for op, rev in zip(op_profit_series, revenue_series)]
    ebitda_margin_series = [safe_divide(eb, rev) for eb, rev in zip(ebitda_series, revenue_series)]
    net_margin_series = [safe_divide(np, rev) for np, rev in zip(net_profit_series, revenue_series)]
    cfo_np_ratio_series = [safe_divide(cfo, np) if np != 0 else 0 for cfo, np in zip(ocf_series, net_profit_series)]
    accruals_ratio_series = [safe_divide(np - cfo, ta) for np, cfo, ta in zip(net_profit_series, ocf_series, total_assets_series)]
    other_income_pbt_series = [safe_divide(oi, pbt) if pbt > 0 else 0 for oi, pbt in zip(other_income_series, pbt_series)]
    expense_ratio_series = [safe_divide(exp, rev) for exp, rev in zip(total_expenses_series, revenue_series)]
    etr_series = [safe_divide(tax, pbt) if pbt > 0 else 0 for tax, pbt in zip(tax_series, pbt_series)]
    rpt_share_series = [safe_divide(rpt, rev) for rpt, rev in zip(rpt_sales_series, revenue_series)]
    capex_intensity_series = [safe_divide(cap, eb) for cap, eb in zip(capex_series, ebitda_series)]
    
    # ============================================================================
    # BUILD TRENDS DICTIONARY
    # ============================================================================
    
    # Revenue growth consistency (calculate YoY growths)
    revenue_yoy = []
    for i in range(1, len(revenue_series)):
        yoy = compute_yoy_change(revenue_series[i], revenue_series[i-1])
        if yoy is not None:
            revenue_yoy.append(yoy)
    
    revenue_growth_std = 0
    if len(revenue_yoy) > 1:
        mean_growth = sum(revenue_yoy) / len(revenue_yoy)
        variance = sum((g - mean_growth) ** 2 for g in revenue_yoy) / len(revenue_yoy)
        revenue_growth_std = variance ** 0.5
    
    trends = {
        "analysis_period": {
            "start_year": sorted_years[0]['year'],
            "end_year": sorted_years[-1]['year'],
            "num_years": num_years,
        },
        
        # Profit Quality Trends
        "revenue_growth_trend": {
            **compute_series_trend(revenue_series),
            "consistency": "stable" if revenue_growth_std < 10 else "volatile" if revenue_growth_std < 25 else "highly_volatile",
            "yoy_std": round(revenue_growth_std, 2),
        },
        "ebit_margin_trend": compute_series_trend(ebit_margin_series),
        "ebitda_margin_trend": compute_series_trend(ebitda_margin_series),
        "net_margin_trend": compute_series_trend(net_margin_series),
        
        # Cash Alignment Trends
        "cfo_trend": compute_series_trend(ocf_series),
        "cfo_np_divergence_trend": {
            **compute_series_trend(cfo_np_ratio_series),
            "alignment": "good" if cfo_np_ratio_series[-1] > 0.8 else "moderate" if cfo_np_ratio_series[-1] > 0.5 else "poor",
        },
        
        # Accruals Trends
        "accruals_ratio_trend": {
            **compute_series_trend(accruals_ratio_series),
            "quality": "high" if accruals_ratio_series[-1] < 0.05 else "moderate" if accruals_ratio_series[-1] < 0.10 else "low",
        },
        "wc_volatility_trend": compute_series_trend(wc_changes_series),
        
        # Non-Recurring Trends
        "other_income_dependence_trend": {
            **compute_series_trend(other_income_pbt_series),
            "dependence": "low" if other_income_pbt_series[-1] < 0.1 else "moderate" if other_income_pbt_series[-1] < 0.25 else "high",
        },
        
        # Expense Trends
        "expense_ratio_trend": {
            **compute_series_trend(expense_ratio_series),
            "stability": "stable" if abs(expense_ratio_series[-1] - expense_ratio_series[0]) < 0.03 else "changing",
        },
        
        # Tax Trends
        "etr_trend": compute_series_trend(etr_series),
        
        # RPT Trends
        "rpt_share_trend": {
            **compute_series_trend(rpt_share_series),
            "concern": "low" if rpt_share_series[-1] < 0.1 else "moderate" if rpt_share_series[-1] < 0.25 else "high",
        },
        
        # Capex Trends
        "capex_intensity_trend": compute_series_trend(capex_intensity_series),
        
        "trend_signals": [],
        "earnings_quality_score": "medium",
    }
    
    # ============================================================================
    # GENERATE TREND SIGNALS
    # ============================================================================
    
    signals = []
    quality_score = 0
    
    # Cash vs Profit Alignment
    if cfo_np_ratio_series[-1] < 0.5:
        signals.append("WEAK_CASH_CONVERSION: CFO/Net Profit < 50% - earnings quality concern")
        quality_score -= 2
    elif cfo_np_ratio_series[-1] > 1.0:
        signals.append("STRONG_CASH_CONVERSION: CFO exceeds Net Profit - high quality earnings")
        quality_score += 2
    
    if ocf_series[-1] < 0:
        signals.append("NEGATIVE_CFO: Operating cash flow is negative despite profits")
        quality_score -= 2
    
    # Accruals Quality
    if accruals_ratio_series[-1] > 0.10:
        signals.append("HIGH_ACCRUALS: Accruals ratio >10% - earnings sustainability risk")
        quality_score -= 2
    elif accruals_ratio_series[-1] < 0.03:
        signals.append("LOW_ACCRUALS: Accruals ratio <3% - earnings well-supported by cash")
        quality_score += 1
    
    # Margin Trends
    if trends["net_margin_trend"]["direction"] == "decreasing":
        signals.append("MARGIN_COMPRESSION: Net profit margin declining")
        quality_score -= 1
    elif trends["net_margin_trend"]["direction"] == "increasing":
        signals.append("MARGIN_EXPANSION: Net profit margin improving")
        quality_score += 1
    
    # Other Income Dependence
    if other_income_pbt_series[-1] > 0.25:
        signals.append("OTHER_INCOME_DEPENDENCE: >25% of PBT from other income - sustainability risk")
        quality_score -= 1
    
    # Revenue Quality
    if trends["revenue_growth_trend"]["consistency"] == "highly_volatile":
        signals.append("REVENUE_VOLATILITY: Inconsistent revenue growth pattern")
        quality_score -= 1
    
    # RPT Concern
    if rpt_share_series[-1] > 0.2:
        signals.append("HIGH_RPT_SALES: >20% revenue from related parties - independence concern")
        quality_score -= 1
    
    # Expense Quality
    if trends["expense_ratio_trend"]["direction"] == "increasing":
        signals.append("EXPENSE_CREEP: Expense ratio trending upward")
        quality_score -= 1
    
    trends["trend_signals"] = signals
    
    # Determine overall earnings quality
    if quality_score >= 3:
        trends["earnings_quality_score"] = "high"
    elif quality_score >= 0:
        trends["earnings_quality_score"] = "medium"
    elif quality_score >= -3:
        trends["earnings_quality_score"] = "low"
    else:
        trends["earnings_quality_score"] = "poor"
    
    # ============================================================================
    # CREATE LLM SUMMARY
    # ============================================================================

    def fmt(value, fmt_str):
        if value is None:
            return "N/A"
        try:
            return format(value, fmt_str)
        except (TypeError, ValueError):
            return "N/A"

    trends["llm_summary"] = f"""
Quality of Earnings Analysis ({trends['analysis_period']['start_year']}-{trends['analysis_period']['end_year']}):
- Revenue Growth: {trends['revenue_growth_trend']['direction']} ({fmt(trends['revenue_growth_trend'].get('cagr', 0), '.1f')}% CAGR, {trends['revenue_growth_trend']['consistency']})
- EBITDA Margin: {trends['ebitda_margin_trend']['direction']} ({fmt(trends['ebitda_margin_trend'].get('start_value'), '.2%')} → {fmt(trends['ebitda_margin_trend'].get('end_value'), '.2%')})
- Net Profit Margin: {trends['net_margin_trend']['direction']} ({fmt(trends['net_margin_trend'].get('start_value'), '.2%')} → {fmt(trends['net_margin_trend'].get('end_value'), '.2%')})
- CFO/Net Profit: {trends['cfo_np_divergence_trend']['alignment']} alignment ({fmt(cfo_np_ratio_series[-1], '.2f')}x)
- Accruals Quality: {trends['accruals_ratio_trend']['quality']} (ratio: {accruals_ratio_series[-1]:.2%})
- Other Income Dependence: {trends['other_income_dependence_trend']['dependence']} ({other_income_pbt_series[-1]:.1%} of PBT)
- RPT Share: {trends['rpt_share_trend']['concern']} concern ({rpt_share_series[-1]:.1%} of revenue)
- Earnings Quality Score: {trends['earnings_quality_score'].upper()}
- Key Signals: {', '.join(signals) if signals else 'None'}
""".strip()
    
    return trends


def transform_for_qoe_analysis(raw_data: dict) -> dict:
    """
    Main entry point for QoE analysis transformation.
    
    Input: {"company": "XXX", "financial_data": {"financial_years": [...]}}
    Output: {"company": "XXX", "metrics": {...}, "qoe_trends": {...}}
    """
    company = raw_data.get('company', 'UNKNOWN')
    years_data = raw_data.get('financial_data', {}).get('financial_years', [])
    
    if not years_data:
        raise ValueError("No financial years data found in input")
    
    # Sort by year
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    latest_year = sorted_years[-1]
    prev_year = sorted_years[-2] if len(sorted_years) > 1 else None
    
    # Compute metrics for latest year
    latest_metrics = compute_qoe_metrics(latest_year, prev_year)
    
    # Compute QoE trends
    qoe_trends = compute_qoe_trends(years_data)
    
    # Build output
    output = {
        'company': company,
        'analysis_type': 'qoe',
        'metrics': {
            str(latest_year['year']): latest_metrics
        },
        'qoe_trends': qoe_trends,
    }
    
    return output
