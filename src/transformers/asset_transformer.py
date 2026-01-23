"""
Asset Quality Analyst Transformer

Computes metrics and trends specific to asset quality analysis:
- Asset Composition & Structure
- Asset Quality Ratios
- Asset Utilisation & Productivity
- Receivables & Inventory Quality
- Capitalisation & Aggressiveness Checks
- Earnings Backing of Assets
- Related Party Asset Risk
"""

from typing import Dict, List, Any, Optional
from .base_transformer import safe_divide, compute_cagr, compute_yoy_change, get_trend_direction, compute_series_trend


def compute_asset_metrics(year_data: Dict[str, Any], prev_year_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Compute comprehensive Asset Quality metrics for a single year.
    
    Categories:
    - Asset Composition & Structure
    - Asset Quality Ratios
    - Asset Utilisation & Productivity
    - Receivables & Inventory Quality
    - Capitalisation & Aggressiveness
    - Earnings Backing of Assets
    - Related Party Asset Risk
    """
    
    # ============================================================================
    # EXTRACT BASE VALUES
    # ============================================================================
    
    # Balance Sheet - Assets
    total_assets = float(year_data.get('total_assets', 0) or 0)
    fixed_assets = float(year_data.get('fixed_assets', 0) or 0)  # Net Block
    gross_block = float(year_data.get('gross_block', 0) or 0)
    accumulated_depreciation = float(year_data.get('accumulated_depreciation', 0) or 0)
    intangible_assets = float(year_data.get('intangible_assets', 0) or 0)
    cwip = float(year_data.get('cwip', 0) or 0)  # Capital Work in Progress
    investments = float(year_data.get('investments', 0) or 0)
    receivables = float(year_data.get('trade_receivables', 0) or 0)
    inventories = float(year_data.get('inventories', 0) or 0)
    loans_advances = float(year_data.get('loans_n_advances', 0) or 0)
    other_assets = float(year_data.get('other_asset_items', 0) or 0)
    
    # Income Statement
    revenue = float(year_data.get('revenue', 0) or 0)
    operating_profit = float(year_data.get('operating_profit', 0) or 0)
    depreciation = float(year_data.get('depreciation', 0) or 0)
    
    # Cash Flow
    ocf = float(year_data.get('cash_from_operating_activity', 0) or 0)
    capex = abs(float(year_data.get('fixed_assets_purchased', 0) or 0))
    
    # Related Party
    rpt_receivables = float(year_data.get('related_party_receivables', 0) or 0)
    
    # Derived Values
    ebitda = operating_profit + depreciation
    tangible_assets = total_assets - intangible_assets
    
    # Previous year values for growth calculations
    prev_revenue = float(prev_year_data.get('revenue', revenue) or revenue) if prev_year_data else revenue
    prev_receivables = float(prev_year_data.get('trade_receivables', receivables) or receivables) if prev_year_data else receivables
    prev_inventory = float(prev_year_data.get('inventories', inventories) or inventories) if prev_year_data else inventories
    prev_total_assets = float(prev_year_data.get('total_assets', total_assets) or total_assets) if prev_year_data else total_assets
    
    # ============================================================================
    # COMPUTE METRICS
    # ============================================================================
    
    metrics = {
        # Meta
        'year': year_data.get('year'),
        
        # ========================================================================
        # ASSET COMPOSITION & STRUCTURE
        # ========================================================================
        'total_assets': total_assets,
        'fixed_assets': fixed_assets,
        'gross_block': gross_block,
        'accumulated_depreciation': accumulated_depreciation,
        'intangible_assets': intangible_assets,
        'cwip': cwip,
        'investments': investments,
        'trade_receivables': receivables,
        'inventories': inventories,
        'loans_advances': loans_advances,
        'other_assets': other_assets,
        
        # ========================================================================
        # ASSET QUALITY RATIOS
        # ========================================================================
        'fixed_assets_to_total': safe_divide(fixed_assets, total_assets),
        'intangibles_to_total': safe_divide(intangible_assets, total_assets),
        'tangibles_to_total': safe_divide(tangible_assets, total_assets),
        'accum_dep_to_gross': safe_divide(accumulated_depreciation, gross_block),
        'cwip_to_gross': safe_divide(cwip, gross_block),
        'investments_to_total': safe_divide(investments, total_assets),
        
        # ========================================================================
        # ASSET UTILISATION & PRODUCTIVITY
        # ========================================================================
        'asset_turnover': safe_divide(revenue, total_assets),
        'fixed_asset_turnover': safe_divide(revenue, fixed_assets),
        'capital_intensity': safe_divide(total_assets, revenue),
        
        # ========================================================================
        # RECEIVABLES & INVENTORY QUALITY
        # ========================================================================
        'receivables_to_revenue': safe_divide(receivables, revenue),
        'inventory_to_revenue': safe_divide(inventories, revenue),
        'receivables_growth_gap': (compute_yoy_change(receivables, prev_receivables) or 0) - (compute_yoy_change(revenue, prev_revenue) or 0) if prev_year_data else 0,
        'inventory_growth_gap': (compute_yoy_change(inventories, prev_inventory) or 0) - (compute_yoy_change(revenue, prev_revenue) or 0) if prev_year_data else 0,
        
        # ========================================================================
        # CAPITALISATION & AGGRESSIVENESS
        # ========================================================================
        'capex': capex,
        'capex_to_revenue': safe_divide(capex, revenue),
        'capex_to_ebitda': safe_divide(capex, ebitda),
        'asset_growth_gap': (compute_yoy_change(total_assets, prev_total_assets) or 0) - (compute_yoy_change(revenue, prev_revenue) or 0) if prev_year_data else 0,
        
        # ========================================================================
        # EARNINGS BACKING OF ASSETS
        # ========================================================================
        'operating_profit_to_assets': safe_divide(operating_profit, total_assets),
        'ebitda_to_assets': safe_divide(ebitda, total_assets),
        'cfo_to_assets': safe_divide(ocf, total_assets),
        
        # ========================================================================
        # RELATED PARTY ASSET RISK
        # ========================================================================
        'rpt_receivables': rpt_receivables,
        'rpt_receivables_to_trade': safe_divide(rpt_receivables, receivables),
        'rpt_receivables_to_total': safe_divide(rpt_receivables, total_assets),
        
        # ========================================================================
        # CONTEXT METRICS
        # ========================================================================
        'revenue': revenue,
        'operating_profit': operating_profit,
        'ebitda': ebitda,
    }
    
    return metrics


def compute_asset_trends(years_data: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compute comprehensive Asset Quality trend analysis.
    
    Tracks 13 key trends for asset quality assessment.
    """
    if len(years_data) < 2:
        return {"insufficient_data": True, "years_available": len(years_data)}
    
    sorted_years = sorted(years_data, key=lambda x: x['year'])
    num_years = len(sorted_years)
    
    # ============================================================================
    # EXTRACT TIME SERIES (with type conversion)
    # ============================================================================
    
    def get_float(data, key, default=0):
        val = data.get(key, default)
        return float(val) if val is not None else default
    
    total_assets_series = [get_float(y, 'total_assets') for y in sorted_years]
    fixed_assets_series = [get_float(y, 'fixed_assets') for y in sorted_years]
    intangible_series = [get_float(y, 'intangible_assets') for y in sorted_years]
    gross_block_series = [get_float(y, 'gross_block') for y in sorted_years]
    accum_dep_series = [get_float(y, 'accumulated_depreciation') for y in sorted_years]
    receivables_series = [get_float(y, 'trade_receivables') for y in sorted_years]
    inventory_series = [get_float(y, 'inventories') for y in sorted_years]
    revenue_series = [get_float(y, 'revenue') for y in sorted_years]
    ocf_series = [get_float(y, 'cash_from_operating_activity') for y in sorted_years]
    capex_series = [abs(get_float(y, 'fixed_assets_purchased')) for y in sorted_years]
    rpt_recv_series = [get_float(y, 'related_party_receivables') for y in sorted_years]
    depreciation_series = [get_float(y, 'depreciation') for y in sorted_years]
    op_profit_series = [get_float(y, 'operating_profit') for y in sorted_years]
    ebitda_series = [op + dep for op, dep in zip(op_profit_series, depreciation_series)]
    
    # Compute derived ratio series
    intangible_share_series = [safe_divide(i, t) for i, t in zip(intangible_series, total_assets_series)]
    accum_dep_ratio_series = [safe_divide(a, g) for a, g in zip(accum_dep_series, gross_block_series)]
    asset_turnover_series = [safe_divide(r, t) for r, t in zip(revenue_series, total_assets_series)]
    fixed_turnover_series = [safe_divide(r, f) for r, f in zip(revenue_series, fixed_assets_series)]
    receivables_intensity_series = [safe_divide(r, rev) for r, rev in zip(receivables_series, revenue_series)]
    inventory_intensity_series = [safe_divide(i, rev) for i, rev in zip(inventory_series, revenue_series)]
    capex_intensity_series = [safe_divide(c, eb) for c, eb in zip(capex_series, ebitda_series)]
    cfo_to_assets_series = [safe_divide(c, t) for c, t in zip(ocf_series, total_assets_series)]
    rpt_recv_ratio_series = [safe_divide(r, t) for r, t in zip(rpt_recv_series, receivables_series)]
    
    # Asset growth vs revenue growth divergence
    asset_rev_divergence = []
    for i in range(1, len(sorted_years)):
        asset_growth = compute_yoy_change(total_assets_series[i], total_assets_series[i-1]) or 0
        rev_growth = compute_yoy_change(revenue_series[i], revenue_series[i-1]) or 0
        asset_rev_divergence.append(asset_growth - rev_growth)
    
    # ============================================================================
    # BUILD TRENDS DICTIONARY
    # ============================================================================
    
    trends = {
        "analysis_period": {
            "start_year": sorted_years[0]['year'],
            "end_year": sorted_years[-1]['year'],
            "num_years": num_years,
        },
        
        # Growth Trends
        "total_asset_growth_trend": compute_series_trend(total_assets_series),
        "fixed_asset_growth_trend": compute_series_trend(fixed_assets_series),
        "intangible_growth_trend": compute_series_trend(intangible_series),
        
        # Composition Trends
        "intangible_share_trend": {
            **compute_series_trend(intangible_share_series),
            "concern": "high" if intangible_share_series[-1] > 0.2 else "moderate" if intangible_share_series[-1] > 0.1 else "low",
        },
        "accum_dep_ratio_trend": compute_series_trend(accum_dep_ratio_series),
        
        # Productivity Trends
        "asset_turnover_trend": {
            **compute_series_trend(asset_turnover_series),
            "efficiency": "improving" if asset_turnover_series[-1] > asset_turnover_series[0] else "declining",
        },
        "fixed_turnover_trend": compute_series_trend(fixed_turnover_series),
        
        # Quality Trends
        "receivables_intensity_trend": {
            **compute_series_trend(receivables_intensity_series),
            "quality": "concern" if receivables_intensity_series[-1] > 0.2 else "acceptable",
        },
        "inventory_intensity_trend": compute_series_trend(inventory_intensity_series),
        
        # Capex Trends
        "capex_intensity_trend": compute_series_trend(capex_intensity_series),
        
        # Divergence
        "asset_revenue_divergence_trend": {
            "values": [round(d, 2) for d in asset_rev_divergence],
            "avg_divergence": round(sum(asset_rev_divergence) / len(asset_rev_divergence), 2) if asset_rev_divergence else 0,
            "aggressive": sum(1 for d in asset_rev_divergence if d > 5) > len(asset_rev_divergence) / 2,
        },
        
        # Cash Backing
        "cfo_to_assets_trend": compute_series_trend(cfo_to_assets_series),
        
        # RPT Risk
        "rpt_receivables_trend": {
            **compute_series_trend(rpt_recv_ratio_series),
            "risk": "high" if rpt_recv_ratio_series[-1] > 0.2 else "moderate" if rpt_recv_ratio_series[-1] > 0.1 else "low",
        },
        
        "trend_signals": [],
        "asset_quality_score": "medium",
    }
    
    # ============================================================================
    # GENERATE TREND SIGNALS
    # ============================================================================
    
    signals = []
    quality_score = 0
    
    # Asset Growth vs Revenue
    if trends["asset_revenue_divergence_trend"]["aggressive"]:
        signals.append("AGGRESSIVE_CAPITALISATION: Asset growth consistently exceeds revenue growth")
        quality_score -= 2
    
    # Intangible Risk
    if intangible_share_series[-1] > 0.2:
        signals.append("HIGH_INTANGIBLES: Intangible assets >20% of total - impairment risk")
        quality_score -= 1
    
    if trends["intangible_share_trend"]["direction"] == "increasing":
        signals.append("RISING_INTANGIBLES: Intangible asset share increasing")
        quality_score -= 1
    
    # Asset Turnover
    if trends["asset_turnover_trend"]["direction"] == "decreasing":
        signals.append("DECLINING_EFFICIENCY: Asset turnover ratio falling")
        quality_score -= 1
    elif trends["asset_turnover_trend"]["direction"] == "increasing":
        signals.append("IMPROVING_EFFICIENCY: Asset turnover improving")
        quality_score += 1
    
    # Receivables Quality
    if receivables_intensity_series[-1] > 0.2:
        signals.append("HIGH_RECEIVABLES: Receivables >20% of revenue - collection risk")
        quality_score -= 1
    
    if trends["receivables_intensity_trend"]["direction"] == "increasing":
        signals.append("RISING_RECEIVABLES: Receivables intensity increasing")
        quality_score -= 1
    
    # CFO Backing
    if cfo_to_assets_series[-1] < 0:
        signals.append("NEGATIVE_CFO_BACKING: Assets not backed by positive operating cash flow")
        quality_score -= 2
    elif cfo_to_assets_series[-1] > 0.1:
        signals.append("STRONG_CFO_BACKING: Healthy cash flow return on assets")
        quality_score += 1
    
    # Depreciation
    if accum_dep_ratio_series[-1] > 0.7:
        signals.append("AGING_ASSETS: Accumulated depreciation >70% - assets nearing end of life")
        quality_score -= 1
    
    # RPT Risk
    if rpt_recv_ratio_series[-1] > 0.2:
        signals.append("HIGH_RPT_RECEIVABLES: >20% of receivables from related parties")
        quality_score -= 1
    
    trends["trend_signals"] = signals
    
    # Determine overall asset quality
    if quality_score >= 2:
        trends["asset_quality_score"] = "high"
    elif quality_score >= 0:
        trends["asset_quality_score"] = "medium"
    elif quality_score >= -3:
        trends["asset_quality_score"] = "low"
    else:
        trends["asset_quality_score"] = "poor"
    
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
Asset Quality Analysis ({trends['analysis_period']['start_year']}-{trends['analysis_period']['end_year']}):
- Total Asset Growth: {trends['total_asset_growth_trend']['direction']} ({fmt(trends['total_asset_growth_trend'].get('cagr', 0), '.1f')}% CAGR)
- Fixed Asset Growth: {trends['fixed_asset_growth_trend']['direction']} ({fmt(trends['fixed_asset_growth_trend'].get('cagr', 0), '.1f')}% CAGR)
- Intangible Share: {trends['intangible_share_trend']['concern']} concern ({fmt(intangible_share_series[-1], '.1%')} of total)
- Asset Turnover: {trends['asset_turnover_trend']['efficiency']} ({fmt(asset_turnover_series[0], '.2f')}x → {fmt(asset_turnover_series[-1], '.2f')}x)
- Receivables Intensity: {trends['receivables_intensity_trend']['quality']} ({fmt(receivables_intensity_series[-1], '.1%')} of revenue)
- Asset vs Revenue Growth: {'Aggressive' if trends['asset_revenue_divergence_trend']['aggressive'] else 'Balanced'}
- CFO/Assets: {fmt(cfo_to_assets_series[-1], '.1%')}
- RPT Receivables Risk: {trends['rpt_receivables_trend']['risk']}
- Asset Quality Score: {trends['asset_quality_score'].upper()}
- Key Signals: {', '.join(signals) if signals else 'None'}
""".strip()
    
    return trends


def transform_for_asset_analysis(raw_data: dict) -> dict:
    """
    Main entry point for Asset Quality analysis transformation.
    
    Input: {"company": "XXX", "financial_data": {"financial_years": [...]}}
    Output: {"company": "XXX", "metrics": {...}, "asset_trends": {...}}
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
    latest_metrics = compute_asset_metrics(latest_year, prev_year)
    
    # Compute asset quality trends
    asset_trends = compute_asset_trends(years_data)
    
    # Build output
    output = {
        'company': company,
        'analysis_type': 'asset',
        'metrics': {
            str(latest_year['year']): latest_metrics
        },
        'asset_trends': asset_trends,
    }
    
    return output
