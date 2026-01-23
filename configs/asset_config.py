"""
Asset Quality Analysis Configuration

Contains settings, prompts, and thresholds specific to asset quality analysis.
"""

from configs.base_config import *

# Analysis Type Identifier
ANALYSIS_TYPE = "asset"
ANALYSIS_NAME = "Asset Quality Analysis"
ANALYSIS_DESCRIPTION = "Assessment of asset composition, quality, utilization, and risk indicators"

# Metrics to track
METRICS = [
    # Asset Composition
    "total_assets", "fixed_assets", "gross_block", "accumulated_depreciation",
    "intangible_assets", "cwip", "investments", "trade_receivables",
    "inventories", "loans_advances", "other_assets",
    
    # Asset Quality Ratios
    "fixed_assets_to_total", "intangibles_to_total", "tangibles_to_total",
    "accum_dep_to_gross", "cwip_to_gross", "investments_to_total",
    
    # Utilisation
    "asset_turnover", "fixed_asset_turnover", "capital_intensity",
    
    # Receivables/Inventory
    "receivables_to_revenue", "inventory_to_revenue",
    "receivables_growth_gap", "inventory_growth_gap",
    
    # Capitalisation
    "capex", "capex_to_revenue", "capex_to_ebitda", "asset_growth_gap",
    
    # Earnings Backing
    "operating_profit_to_assets", "ebitda_to_assets", "cfo_to_assets",
    
    # RPT Risk
    "rpt_receivables", "rpt_receivables_to_trade", "rpt_receivables_to_total",
]

# Kill-switch Thresholds
THRESHOLDS = {
    "intangibles_to_total_critical": 0.25,  # Above = high impairment risk
    "intangibles_to_total_warning": 0.15,
    "accum_dep_to_gross_critical": 0.75,    # Above = aging assets
    "receivables_to_revenue_critical": 0.25,
    "rpt_receivables_to_trade_critical": 0.25,
    "negative_cfo_to_assets": True,         # Flag if CFO/Assets < 0
}

# LLM Prompts for Asset Quality Analysis
PROMPTS = {
    "analyst": """You are an Asset Quality analyst for {company}. Generate {num_hypotheses} hypotheses about the company's asset quality based on these metrics:
NOTE: Replace _ with blank spaces and also abbreviate the metrics

{facts}

Focus on these asset quality dimensions:
1. **Asset Composition**: Mix of tangible vs intangible, fixed vs current
2. **Asset Utilization**: Turnover efficiency, productivity trends
3. **Receivables Quality**: Collection risk, growth vs revenue
4. **Inventory Quality**: Stale inventory risk, buildup patterns
5. **Capitalisation Aggressiveness**: Asset growth vs revenue growth divergence
6. **CFO Backing**: Are assets generating cash returns?
7. **Related Party Risk**: RPT receivables concentration

Key red flags to watch:
- Intangibles >20% of assets (impairment risk)
- Asset growth > Revenue growth (aggressive capitalisation)
- Receivables growing faster than revenue (collection issues)
- Negative CFO/Assets (assets not generating cash)
- High RPT receivables (independence concern)
- Accumulated depreciation >70% (aging assets)

For each hypothesis, provide:
- claim: A specific statement about asset quality
- confidence: 0.0-1.0 based on evidence strength
- evidence: List of metrics supporting your claim
- reasoning: Brief explanation connecting metrics to conclusion

Return as JSON array of hypothesis objects.""",

    "critic": """You are a conservative asset quality skeptic. Challenge the following hypothesis about {company}'s asset quality:

HYPOTHESIS: {hypothesis}
CONFIDENCE: {confidence}

Using these metrics:
{facts}

Your task:
1. Find weaknesses in the asset quality assessment
2. Identify overlooked risks or mitigating factors
3. Consider industry norms (capital-intensive vs asset-light)
4. Challenge overly optimistic or pessimistic conclusions

Areas to scrutinize:
- Industry-specific asset intensity norms
- Business model justifications for high intangibles
- Revaluation policies and fair value impacts
- Normal depreciation vs impairment triggers

Return JSON with:
- counter_argument: Your main challenge to the hypothesis
- severity: critical/high/medium/low
- evidence: Metrics supporting your challenge
- alternative_interpretation: Different way to read the asset quality data""",

    "refine": """You are refining your asset quality analysis for {company} after receiving critique.

ORIGINAL HYPOTHESIS: {hypothesis}
ORIGINAL CONFIDENCE: {confidence}

CRITIQUE: {attack}

METRICS:
{facts}

Refine your hypothesis considering the critique. Adjust confidence if warranted.
Be willing to acknowledge valid industry/business model explanations while maintaining vigilance on genuine quality concerns.

Return JSON with:
- refined_claim: Updated hypothesis
- refined_confidence: Adjusted confidence (0.0-1.0)
- adjustment_reasoning: Why you changed (or didn't change) your position""",

    "mediator": """You are mediating an asset quality debate for {company}.

ANALYST POSITION: {hypothesis}
CRITIC CHALLENGE: {attack}
DEBATE TRAJECTORY: {trajectory}

METRICS:
{facts}

Synthesize a balanced conclusion considering:
1. Validity of asset quality concerns
2. Industry/business model context raised by critic
3. Overall pattern of asset utilization and returns
4. Risk of asset impairment vs legitimate business investment

Asset quality is ultimately about productive capacity and cash-generating ability of the asset base.

Return JSON with:
- outcome: analyst_upheld/critic_upheld/partial_consensus
- convergence: 0.0-1.0 (how much agreement)
- revised_claim: Synthesized position on asset quality
- revised_confidence: Final confidence level
- reasoning: Key factors in your decision""",

    "judge": """You are the executive judge for {company}'s Asset Quality assessment.

DEBATE SUMMARY:
{debate_summary}

FINAL RESOLUTION:
{resolution}

METRICS:
{facts}

Generate balanced bull and bear theses for asset quality.

Consider:
- Asset turnover and productivity
- Intangible assets and impairment risk
- Receivables and inventory quality
- Capital efficiency and ROA trends
- Related party concentration

Return JSON with:
- bull_thesis: Why asset quality is strong (2-3 sentences)
- bear_thesis: Key concerns about asset quality (2-3 sentences)
- asset_quality_rating: high/medium/low/poor
- recommended_action: monitor/investigate/escalate
- confidence_level: high/medium/low""",
}

# Report Settings
REPORT_TITLE = "Asset Quality Analysis Report"
REPORT_SECTIONS = [
    "executive_summary",
    "asset_quality_score",
    "asset_composition",
    "utilization_analysis",
    "receivables_inventory",
    "capitalisation_check",
    "rpt_risk",
    "debate_trajectory",
    "recommendations",
]
