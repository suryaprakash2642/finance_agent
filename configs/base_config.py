"""
Base configuration for Finance AgentV2 pipeline.
Contains shared settings across all analysis types.
"""

# LLM Configuration
LLM_MODEL = "mistralai/mistral-7b-instruct"
LLM_TEMPERATURE = 0.7
LLM_MAX_TOKENS = 1000

# Debate Parameters
MAX_ROUNDS = 3
CONVERGENCE_THRESHOLD = 0.70  # Min confidence for convergence
GAP_THRESHOLD = 30.0  # Max gap for convergence
STAGNATION_THRESHOLD = 0.05  # Delta below which is stagnation

# Hypothesis Generation
NUM_HYPOTHESES = 5  # Recommended: 3-7 (3=quick, 5=standard, 7=deep)

# Blackboard Settings
ENFORCE_ACL = False  # Access control for lanes
EVENT_STORE_TYPE = "in_memory"

# Report Settings
REPORT_OUTPUT_DIR = "output"
REPORT_FORMAT = "markdown"

# General Settings
COMPANY_NAME = "BBOX"  # Default, can be overridden
DATA_INPUT_FILE = "input_json.txt"
