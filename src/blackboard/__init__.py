"""
Blackboard module - Truth surface and governance

Phase 0 locked specification (bb.v1)
Epic 1: Blackboard Foundation
"""

from .constants import (
    # Enums
    LaneType,
    RoleType,
    ConsensusState,
    HypothesisStatus,
    # ACL
    LANE_ACL_MAPPING,
    WRITE_ACL,
    # Metadata
    SCHEMA_VERSION,
    SCHEMA_LOCK_DATE,
    # TTL/Staleness (Story 1.4)
    DEFAULT_HYPOTHESIS_TTL_ROUNDS,
    DEFAULT_MIN_QUALITY_SCORE,
    BENCHMARK_STALENESS_DAYS,
)

from .models import (
    # Envelope
    BlackboardEnvelope,
    # Data Quality
    DataQuality,
    # Payloads
    FactPayload,
    HypothesisPayload,
    AttackPayload,
    ResolutionPayload,
    FinalPayload,
    # Full Entries
    FactEntry,
    HypothesisEntry,
    AttackEntry,
    ResolutionEntry,
    FinalEntry,
    # Supporting types
    OverrideRecord,
    # Union type
    BlackboardEntry,
)

from .validation import (
    enforce_write_acl,
    validate_envelope,
)

from .exceptions import (
    BlackboardException,
    ACLViolation,
    ReferentialIntegrityError,
    VersioningError,
)

from .event_store import (
    EventStore,
    InMemoryEventStore,
)

# Story 1.4: TTL/Staleness Policy
from .staleness import (
    ExpirationReason,
    ExpirationResult,
    StalenessReport,
    HypothesisTTLPolicy,
    StalenessChecker,
    filter_active_hypotheses,
    filter_fresh_facts,
    generate_staleness_report,
)

from .safety_valve import (
    SafetyValveTrigger,
    SafetyValveTriggerEvent,
    SafetyValveResult,
    SafetyValveEvaluator,
    check_safety_valve,
)

# Story 1.5: Replay Harness + Audit Checklist
from .replay import (
    TimelineEvent,
    ReplayResult,
    ValidationDifference,
    DeterministicValidationResult,
    AuditChecklistResult,
    TimelineReconstructor,
    DeterministicReplayValidator,
    AuditChecklist,
    replay_timeline,
    validate_deterministic_replay,
    run_audit_checklist,
)

# EPIC 4: Debate (Stories 4.1, 4.2, 4.3, 4.4, 4.5)
from .debate import (
    # Enums
    DebateState,
    TerminationReason,
    ManualReviewTriggerType,
    # Models
    DebateRound,
    DebateMetrics,
    DebateResult,
    TerminationPolicy,
    ConsensusConfig,
    ManualReviewTrigger,
    ManualReviewPacket,
    # Classes
    DebateOrchestrator,
    TerminationChecker,
    DebateMetricsCalculator,
    ConsensusScorer,
    ManualReviewPacketAssembler,
)

# EPIC 5: Correlation (Stories 5.1, 5.2, 5.3)
from .correlation import (
    # Enums
    RuleSeverity,
    RuleAction,
    ConditionOperator,
    # Models
    RuleCondition,
    CorrelationRule,
    OverrideTrace,
    CorrelationResult,
    # Classes
    CorrelationEngine,
    OverrideTracer,
    # Rulebook
    V1_RULEBOOK,
    get_rulebook,
)

# EPIC 6: Judge (Stories 6.1, 6.2, 6.3)
from .judge import (
    # Enums
    ConvictionLevel,
    UncertaintySource,
    KillSwitchStatus,
    # Models
    KillSwitch,
    JudgeDecision,
    EvidenceMapping,
    AuditBundle,
    # Decision Builder
    JudgeDecisionBuilder,
    # Kill-Switch
    FAILURE_MODES,
    KillSwitchGenerator,
    # Audit
    AuditBundleGenerator,
)

# EPIC 7: Production Ops (Stories 7.1, 7.2, 7.3)
from .ops import (
    # Timeline (Story 7.1)
    TimelineEvent,
    RunTimeline,
    TimelineTracer,
    # Fallback (Story 7.2)
    FallbackMode,
    FallbackResult,
    SafeFallbackHandler,
    # Policy (Story 7.3)
    PolicyType,
    PolicyViolation,
    PolicyEnforcer,
)

# EPIC 8: Persistent Memory (Stories 8.1, 8.2, 8.3)
from .memory import (
    # Feedback (Story 8.1)
    CorrectnessLabel,
    OutcomeFeedback,
    FeedbackStore,
    # Patterns (Story 8.2)
    Pattern,
    PatternWarning,
    PatternLibrary,
    # Decay (Story 8.3)
    DecayPolicy,
    DecayResult,
    DecayManager,
)

# EPIC 2: Sector-Aware Intelligence (Story 2.1, 2.2, 2.3)
from .benchmarking import (
    # Enums
    BenchmarkSource,
    FallbackType,
    # Provenance
    BenchmarkProvenance,
    # Threshold data
    RatioThresholds,
    ThresholdProfile,
    # Fallback result
    BenchmarkFallbackResult,
    # Sector benchmark
    SectorBenchmark,
    # Adapters
    BenchmarkAdapter,
    StaticV1Adapter,
    FileBenchmarkAdapter,
    # Generator
    ThresholdProfileGenerator,
    # Fallback
    FallbackResolver,
    PROXY_SECTOR_MAPPING,
)

# EPIC 3: Hypothesis Governance (Story 3.1, 3.2, 3.3, 3.4)
from .governance import (
    # Configuration
    HypothesisBudget,
    EvidenceStandard,
    # Results
    ValidationResult,
    BudgetCheckResult,
    EvidenceValidationResult,
    ReferenceValidationResult,
    # Routing
    HypothesisRouting,
    # Enforcers
    HypothesisBudgetEnforcer,
    EvidenceValidator,
    is_critical_claim,
    ReferenceValidator,
)


__all__ = [
    # Enums
    "LaneType",
    "RoleType",
    "ConsensusState",
    "HypothesisStatus",
    # Envelope
    "BlackboardEnvelope",
    # Data Quality
    "DataQuality",
    # Payloads
    "FactPayload",
    "HypothesisPayload",
    "AttackPayload",
    "ResolutionPayload",
    "FinalPayload",
    # Full Entries
    "FactEntry",
    "HypothesisEntry",
    "AttackEntry",
    "ResolutionEntry",
    "FinalEntry",
    # Supporting types
    "OverrideRecord",
    # Union type
    "BlackboardEntry",
    # ACL
    "LANE_ACL_MAPPING",
    "WRITE_ACL",
    # Metadata
    "SCHEMA_VERSION",
    "SCHEMA_LOCK_DATE",
    # Validation
    "enforce_write_acl",
    "validate_envelope",
    # Exceptions
    "BlackboardException",
    "ACLViolation",
    "ReferentialIntegrityError",
    "VersioningError",
    # Event Store
    "EventStore",
    "InMemoryEventStore",
    # TTL/Staleness (Story 1.4)
    "DEFAULT_HYPOTHESIS_TTL_ROUNDS",
    "DEFAULT_MIN_QUALITY_SCORE",
    "BENCHMARK_STALENESS_DAYS",
    "ExpirationReason",
    "ExpirationResult",
    "StalenessReport",
    "HypothesisTTLPolicy",
    "StalenessChecker",
    "filter_active_hypotheses",
    "filter_fresh_facts",
    "generate_staleness_report",
    # Safety Valve (Story 1.4)
    "SafetyValveTrigger",
    "SafetyValveTriggerEvent",
    "SafetyValveResult",
    "SafetyValveEvaluator",
    "check_safety_valve",
    # Replay (Story 1.5)
    "TimelineEvent",
    "ReplayResult",
    "ValidationDifference",
    "DeterministicValidationResult",
    "AuditChecklistResult",
    "TimelineReconstructor",
    "DeterministicReplayValidator",
    "AuditChecklist",
    "replay_timeline",
    "validate_deterministic_replay",
    "run_audit_checklist",
    # Benchmarking (EPIC 2: Stories 2.1, 2.2, 2.3)
    "BenchmarkSource",
    "FallbackType",
    "BenchmarkProvenance",
    "RatioThresholds",
    "ThresholdProfile",
    "BenchmarkFallbackResult",
    "SectorBenchmark",
    "BenchmarkAdapter",
    "StaticV1Adapter",
    "FileBenchmarkAdapter",
    "ThresholdProfileGenerator",
    "FallbackResolver",
    "PROXY_SECTOR_MAPPING",
    # Governance (EPIC 3: Stories 3.1, 3.2, 3.3, 3.4)
    "HypothesisBudget",
    "EvidenceStandard",
    "ValidationResult",
    "BudgetCheckResult",
    "EvidenceValidationResult",
    "ReferenceValidationResult",
    "HypothesisRouting",
    "HypothesisBudgetEnforcer",
    "EvidenceValidator",
    "is_critical_claim",
    "ReferenceValidator",
    # Debate (EPIC 4: Stories 4.1, 4.2, 4.3, 4.4, 4.5)
    "DebateState",
    "TerminationReason",
    "ManualReviewTriggerType",
    "DebateRound",
    "DebateMetrics",
    "DebateResult",
    "TerminationPolicy",
    "ConsensusConfig",
    "ManualReviewTrigger",
    "ManualReviewPacket",
    "DebateOrchestrator",
    "TerminationChecker",
    "DebateMetricsCalculator",
    "ConsensusScorer",
    "ManualReviewPacketAssembler",
    # Correlation (EPIC 5: Stories 5.1, 5.2, 5.3)
    "RuleSeverity",
    "RuleAction",
    "ConditionOperator",
    "RuleCondition",
    "CorrelationRule",
    "OverrideTrace",
    "CorrelationResult",
    "CorrelationEngine",
    "OverrideTracer",
    "V1_RULEBOOK",
    "get_rulebook",
    # Judge (EPIC 6: Stories 6.1, 6.2, 6.3)
    "ConvictionLevel",
    "UncertaintySource",
    "KillSwitchStatus",
    "KillSwitch",
    "JudgeDecision",
    "EvidenceMapping",
    "AuditBundle",
    "JudgeDecisionBuilder",
    "FAILURE_MODES",
    "KillSwitchGenerator",
    "AuditBundleGenerator",
    # Ops (EPIC 7: Stories 7.1, 7.2, 7.3)
    "TimelineEvent",
    "RunTimeline",
    "TimelineTracer",
    "FallbackMode",
    "FallbackResult",
    "SafeFallbackHandler",
    "PolicyType",
    "PolicyViolation",
    "PolicyEnforcer",
    # Memory (EPIC 8: Stories 8.1, 8.2, 8.3)
    "CorrectnessLabel",
    "OutcomeFeedback",
    "FeedbackStore",
    "Pattern",
    "PatternWarning",
    "PatternLibrary",
    "DecayPolicy",
    "DecayResult",
    "DecayManager",
]

__version__ = "bb.v1"

