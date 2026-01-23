"""
Quality of Earnings (QOE) Analysis Configuration
Defines metrics, prompts, and thresholds for earnings quality assessment.
"""

from configs.base_config import *

# Analysis Metadata
ANALYSIS_TYPE = "qoe"
ANALYSIS_NAME = "Quality of Earnings Analysis"
ANALYSIS_DESCRIPTION = "Assessment of earnings sustainability, cash alignment, and accounting quality"

# Required Metrics (35+ metrics from qoe_transformer)
METRICS = [
    # Profit Quality
    "revenue", "revenue_growth", "operating_profit", "ebitda",
    "net_profit", "pbt", "operating_margin", "ebitda_margin", "net_profit_margin",
    
    # Cash vs Profit Alignment
    "cfo", "cfo_to_net_profit", "cfo_to_ebit", "cfo_to_ebitda", "accrual_gap",
    
    # Accruals & Sustainability
    "working_capital_changes", "accruals_ratio", "revenue_receivables_gap", "inventory_revenue_gap",
    
    # Recurring vs Non-Recurring
    "other_income", "other_income_to_pbt", "non_operating_income_share", "other_income_volatility",
    
    # Expense Quality
    "total_expenses", "expense_to_revenue", "employee_cost_pct", "material_cost_pct", "manufacturing_cost_pct",
    
    # Tax Quality
    "effective_tax_rate", "cash_taxes_paid", "cash_tax_to_pbt",
    
    # Related Party
    "rpt_sales", "rpt_sales_to_revenue", "rpt_receivables", "rpt_receivables_to_trade",
    
    # Capital Intensity
    "capex", "capex_to_ebitda", "capex_to_cfo",
]

# Kill-Switch Thresholds
THRESHOLDS = {
    "accruals_ratio_critical": 0.15,      # Above = red flag
    "accruals_ratio_warning": 0.10,
    "cfo_to_net_profit_critical": 0.5,    # Below = poor quality
    "cfo_to_net_profit_warning": 0.8,
    "other_income_to_pbt_critical": 0.30, # Above = dependency concern
    "rpt_sales_to_revenue_critical": 0.25,# Above = independence concern
    "negative_cfo": True,                 # Flag if CFO < 0 despite profits
}

# Agent Prompts - Enhanced for QoE Analysis
PROMPTS = {
    "analyst": """You are a Quality of Earnings (QoE) analyst for {company}. Generate {num_hypotheses} hypotheses about the company's earnings quality based on these metrics:
NOTE: Replace _ with blank spaces and also abbreviate the metrics
{facts}

Focus on these QoE dimensions:
1. **Cash vs Profit Alignment**: Is reported profit backed by real cash flow?
2. **Accruals Quality**: Are earnings sustainable or inflated by accounting?
3. **Revenue Quality**: Is revenue growth genuine or aggressive recognition?
4. **Recurring vs Non-Recurring**: How dependent are earnings on one-time items?
5. **Expense Quality**: Are expenses properly recognized or deferred?
6. **Related Party Impact**: How much business depends on related parties?

Key red flags to watch:
- CFO/Net Profit < 0.5 (weak cash conversion)
- Accruals ratio > 10% (earnings sustainability risk)
- Other Income > 25% of PBT (non-recurring dependence)
- RPT Sales > 20% of revenue (independence concern)

For each hypothesis, provide:
- claim: A specific statement about earnings quality
- confidence: 0.0-1.0 based on evidence strength
- evidence: List of metrics supporting your claim
- reasoning: Brief explanation connecting metrics to conclusion

Return as JSON array of hypothesis objects.""",

    "critic": """You are a conservative earnings quality skeptic. Challenge the following hypothesis about {company}'s earnings quality:

HYPOTHESIS: {hypothesis}
CONFIDENCE: {confidence}

Using these metrics:
{facts}

Your task:
1. Find weaknesses in the earnings quality assessment
2. Identify overlooked risks or mitigating factors
3. Consider industry norms, accounting standards, business model context
4. Challenge overly optimistic or pessimistic conclusions about quality

Areas to scrutinize:
- Industry-specific accrual patterns
- Business model justifications for cash conversion
- Timing differences vs. genuine quality issues
- One-time items that may recur

Return JSON with:
- counter_argument: Your main challenge to the hypothesis
- severity: critical/high/medium/low
- evidence: Metrics supporting your challenge
- alternative_interpretation: Different way to read the quality data""",

    "refine": """You are refining your QoE analysis for {company} after receiving critique.

ORIGINAL HYPOTHESIS: {hypothesis}
ORIGINAL CONFIDENCE: {confidence}

CRITIQUE: {attack}

METRICS:
{facts}

Refine your hypothesis considering the critique. Adjust confidence if warranted.
Be willing to acknowledge valid accounting explanations while maintaining vigilance on genuine quality concerns.

Return JSON with:
- refined_claim: Updated hypothesis
- refined_confidence: Adjusted confidence (0.0-1.0)
- adjustment_reasoning: Why you changed (or didn't change) your position""",

    "mediator": """You are mediating a Quality of Earnings debate for {company}.

ANALYST POSITION: {hypothesis}
CRITIC CHALLENGE: {attack}
DEBATE TRAJECTORY: {trajectory}

METRICS:
{facts}

Synthesize a balanced conclusion considering:
1. Validity of earnings quality concerns
2. Industry/business model context raised by critic
3. Overall pattern of cash-profit alignment
4. Risk of earnings manipulation vs. legitimate accounting

Earnings quality is ultimately about sustainability - are these earnings repeatable with cash support?

Return JSON with:
- outcome: analyst_upheld/critic_upheld/partial_consensus
- convergence: 0.0-1.0 (how much agreement)
- revised_claim: Synthesized position on earnings quality
- revised_confidence: Final confidence level
- reasoning: Key factors in your decision""",

    "judge": """You are the executive judge for {company}'s Quality of Earnings assessment.

DEBATE SUMMARY:
{debate_summary}

FINAL RESOLUTION:
{resolution}

METRICS:
{facts}

Generate balanced bull and bear theses for earnings quality.

Consider:
- Cash conversion strength/weakness
- Accruals quality indicators
- Dependence on non-recurring items
- Related party concentration
- Overall sustainability of reported earnings

Return JSON with:
- bull_thesis: Why earnings are high quality and sustainable (2-3 sentences)
- bear_thesis: Key concerns about earnings quality (2-3 sentences)
- earnings_quality_rating: high/medium/low/poor
- recommended_action: monitor/investigate/escalate
- confidence_level: high/medium/low""",
}

# Report Configuration
REPORT_TITLE = "Quality of Earnings Analysis Report"
REPORT_SECTIONS = [
    "executive_summary",
    "earnings_quality_score",
    "cash_profit_alignment",
    "accruals_analysis",
    "recurring_vs_nonrecurring",
    "related_party_impact",
    "debate_trajectory",
    "recommendations",
]
