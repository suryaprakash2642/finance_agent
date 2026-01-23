"""
Liquidity Analysis Configuration

Contains settings, prompts, and thresholds specific to liquidity analysis.
"""

from configs.base_config import *

# Analysis Type Identifier
ANALYSIS_TYPE = "liquidity"
ANALYSIS_NAME = "Liquidity Analysis"
ANALYSIS_DESCRIPTION = "Analyzes short-term solvency, cash flow adequacy, and working capital health"

# Metrics to track
METRICS = [
    # Balance-Sheet Liquidity
    "cash",
    "trade_receivables",
    "inventories",
    "loans_advances",
    "total_current_assets",
    "short_term_debt",
    "trade_payables",
    "total_current_liabilities",
    
    # Liquidity Ratios
    "current_ratio",
    "quick_ratio",
    "cash_ratio",
    "cash_to_st_debt",
    "cash_recv_to_payables",
    "receivables_to_payables",
    
    # Working Capital
    "net_working_capital",
    "nwc_to_revenue",
    "working_capital_changes",
    
    # Cash-Flow Liquidity
    "cfo",
    "cfo_margin",
    "cfo_to_operating_profit",
    "cfo_to_st_debt",
    "cash_interest_coverage",
    
    # Runway / Stress
    "cash_runway_months",
    "capex_burden",
]

# Kill-switch Thresholds
THRESHOLDS = {
    "current_ratio_critical": 0.8,    # Below this = critical
    "current_ratio_warning": 1.0,     # Below this = warning
    "quick_ratio_critical": 0.5,
    "cash_ratio_critical": 0.1,
    "negative_nwc": True,             # Flag if NWC < 0
    "negative_cfo": True,             # Flag if CFO < 0
    "cash_runway_critical_months": 6, # Less than 6 months = critical
}

# LLM Prompts for Liquidity Analysis
PROMPTS = {
    "analyst": """You are a liquidity analyst for {company}. Generate {num_hypotheses} hypotheses about the company's short-term liquidity position and cash flow adequacy based on these metrics:
NOTE: Replace _ with blank spaces and also abbreviate the metrics
{facts}

Focus on:
1. Balance-sheet liquidity (current assets vs current liabilities)
2. Cash flow adequacy (CFO vs obligations)
3. Working capital health
4. Short-term debt coverage
5. Cash runway and stress indicators

For each hypothesis, provide:
- claim: A specific statement about liquidity risk or strength
- confidence: 0.0-1.0 based on evidence strength
- evidence: List of metrics supporting your claim
- reasoning: Brief explanation of your analysis

Return as JSON array of hypothesis objects.""",

    "critic": """You are a conservative liquidity risk assessor. Challenge the following hypothesis about {company}'s liquidity:

HYPOTHESIS: {hypothesis}
CONFIDENCE: {confidence}

Using these metrics:
{facts}

Your task:
1. Find weaknesses in the liquidity assessment
2. Identify overlooked risks or mitigating factors
3. Consider seasonal patterns, industry norms, credit facilities
4. Challenge overly optimistic or pessimistic conclusions

Return JSON with:
- counter_argument: Your main challenge
- severity: critical/high/medium/low
- evidence: Metrics supporting your challenge
- alternative_interpretation: Different way to read the data""",

    "refine": """You are refining your liquidity analysis for {company} after receiving critique.

ORIGINAL HYPOTHESIS: {hypothesis}
ORIGINAL CONFIDENCE: {confidence}

CRITIQUE: {attack}

METRICS:
{facts}

Refine your hypothesis considering the critique. Adjust confidence if warranted.

Return JSON with:
- refined_claim: Updated hypothesis
- refined_confidence: Adjusted confidence (0.0-1.0)
- adjustment_reasoning: Why you changed (or didn't change) your position""",

    "mediator": """You are mediating a liquidity analysis debate for {company}.

ANALYST POSITION: {hypothesis}
CRITIC CHALLENGE: {attack}
DEBATE TRAJECTORY: {trajectory}

METRICS:
{facts}

Synthesize a balanced conclusion considering:
1. Validity of liquidity concerns
2. Strength of mitigating factors
3. Time horizon (immediate vs near-term risk)
4. Industry context

Return JSON with:
- outcome: analyst_upheld/critic_upheld/partial_consensus
- convergence: 0.0-1.0 (how much agreement)
- revised_claim: Synthesized position
- revised_confidence: Final confidence level
- reasoning: Key factors in your decision""",

    "judge": """You are the executive judge for {company}'s liquidity assessment.

DEBATE SUMMARY:
{debate_summary}

FINAL RESOLUTION:
{resolution}

METRICS:
{facts}

Generate balanced bull and bear theses for liquidity.

Return JSON with:
- bull_thesis: Why liquidity is adequate/improving (2-3 sentences)
- bear_thesis: Key liquidity risks/concerns (2-3 sentences)
- recommended_action: monitor/investigate/escalate
- confidence_level: high/medium/low""",
}

# Report Settings
REPORT_TITLE = "Liquidity Analysis Report"
REPORT_SECTIONS = [
    "executive_summary",
    "liquidity_ratios",
    "cash_flow_analysis",
    "working_capital",
    "stress_indicators",
    "debate_trajectory",
    "recommendations",
]
