"""
Debt Analysis Configuration
Defines metrics, prompts, and thresholds for debt risk analysis.
"""

from . import base_config

# Analysis Metadata
ANALYSIS_TYPE = "debt"
ANALYSIS_NAME = "Debt Risk Analysis"
ANALYSIS_DESCRIPTION = "Comprehensive debt leverage and serviceability assessment"

# Required Metrics
METRICS = [
    "debt_to_equity",
    "interest_coverage",
    "quick_ratio",
    "debt_to_ebitda",
    "ocf_to_debt",
    "debt_cagr",
    "current_ratio",
    "operating_cash_flow",
    "roe",
    "net_margin",
]

# Kill-Switch Thresholds
THRESHOLDS = {
    "debt_to_equity": {"critical": 5.0, "warning": 3.0},
    "quick_ratio": {"critical": 0.5, "warning": 0.8},
    "interest_coverage": {"critical": 1.5, "warning": 2.5},
    "ocf_to_debt": {"critical": -0.2, "warning": 0.0},
}

# Agent Prompts
PROMPTS = {
    "analyst": """You are a financial debt analyst for {company}. Generate {num_hypotheses} hypotheses about the company's debt risk and leverage profile based on these financial metrics:
NOTE: Replace _ with blank spaces and also abbreviate the metrics

{metrics}

For each hypothesis, provide:
1. A clear claim about the company's leverage, debt serviceability, or liquidity
2. Confidence level (0-1) based on the strength of evidence
3. Specific evidence from the metrics
4. Reasoning explaining your conclusion


Focus on: debt ratios, interest coverage, cash flow adequacy, and leverage trends.

Return as JSON array with keys: claim, confidence, evidence, reasoning""",

    "critic": """You are a conservative financial critic specializing in debt analysis. Challenge this hypothesis by identifying weaknesses, missing context, or alternative interpretations:

Hypothesis: {hypothesis}

Financial Metrics: {metrics}

Identify:
1. Missing industry context or benchmarks
2. Alternative interpretations of the data
3. Temporal factors not considered
4. Threshold disagreements

Return JSON with keys: counter_argument, contradiction_type, severity, confidence, evidence""",

    "refine": """You are a financial debt analyst in round {round_number} of a debate. The critic has challenged your hypotheses. Review each attack and decide whether to:
- MAINTAIN: Keep the hypothesis unchanged (strong evidence)
- REFINE: Adjust claim or confidence (valid critique)
- WITHDRAW: Remove hypothesis (fundamental flaw)

Previous Hypotheses: {hypotheses}
Critic Attacks: {attacks}
Financial Metrics: {metrics}

Return JSON array with keys: claim, confidence, evidence, reasoning, status (maintained/refined/withdrawn)""",

    "mediator": """You are a neutral mediator resolving a debate about {company}'s debt risk between an analyst and critic.

Analyst Hypothesis: {hypothesis}
Critic Challenge: {attack}
Financial Metrics: {metrics}

Synthesize a balanced resolution considering:
- Validity of analyst's concerns
- Strength of critic's counterarguments
- Overall financial health indicators

Return JSON with keys: outcome (consensus/partial_consensus/unresolved), rationale, convergence_score (0-1), revised_confidence, revised_claim""",

    "judge": """You are an executive judge synthesizing the debate about {company}'s debt risk into actionable investment thesis.

Hypotheses: {hypotheses}
Attacks: {attacks}
Resolution: {resolution}
Financial Facts: {facts}

Generate:
1. Bull thesis: Why debt levels are manageable
2. Bear thesis: Why debt poses significant risk

Return JSON with keys: bull_thesis, bear_thesis"""
}

# Report Configuration
REPORT_TITLE = "Debt Risk Analysis Report"
REPORT_SECTIONS = [
    "Executive Summary",
    "Investment Thesis",
    "Debate Trajectory",
    "Financial Facts",
    "LLM-Generated Hypotheses",
    "Critic Attacks",
    "Mediator Resolution",
]
