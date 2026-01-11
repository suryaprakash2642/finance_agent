"""
Judge Decision Builder (judge.v1)

EPIC 6: Executive Summary Judge
Story 6.1: Judge Decision Rubric + Output Contract

This module implements the judge decision builder that:
- Consumes resolved + unresolved + overrides + benchmarks
- Outputs required sections (bull/bear thesis, conviction, uncertainty)
"""

from typing import Any, Dict, List, Optional

from ..constants import ConsensusState
from ..models import OverrideRecord
from ..debate.models import DebateResult

from .models import (
    ConvictionLevel,
    UncertaintySource,
    KillSwitch,
    JudgeDecision,
    AuditBundle,
)


class JudgeDecisionBuilder:
    """
    Build complete judge decision from debate inputs.
    
    Story 6.1: Judge Decision Rubric + Output Contract.
    
    Consumes:
    - Resolved items from mediation
    - Unresolved attacks
    - Correlation overrides applied
    - Sector benchmarks (optional)
    - Debate result
    
    Outputs:
    - Bull/bear thesis
    - Conviction level
    - Uncertainty sources
    - SPOF analysis
    - A2 required fields
    
    Example:
        >>> builder = JudgeDecisionBuilder(
        ...     run_id="run_123",
        ...     debate_result=debate_result,
        ... )
        >>> decision = builder.build_decision()
    """
    
    def __init__(
        self,
        run_id: str,
        debate_result: Optional[DebateResult] = None,
        resolved_items: List[str] = None,
        unresolved_items: List[str] = None,
        overrides: List[OverrideRecord] = None,
        sector: str = "unknown",
        benchmark_available: bool = True,
        facts: Dict[str, Any] = None,
        hypotheses: List[Dict[str, Any]] = None,
        # NEW: Accept pre-computed scores when DebateResult not available
        computed_score: float = None,
        computed_confidence: float = None,
        computed_state: "ConsensusState" = None,
        computed_manual_review: bool = None,
    ):
        """
        Initialize decision builder.
        
        Args:
            run_id: Unique run identifier
            debate_result: Result from debate orchestrator
            resolved_items: IDs of resolved attacks
            unresolved_items: IDs of unresolved attacks
            overrides: Correlation overrides applied
            sector: Sector for benchmarking
            benchmark_available: Whether benchmarks are available
            facts: Key facts for thesis generation
            hypotheses: Hypotheses for thesis generation
            computed_score: Pre-computed composite score (0-100)
            computed_confidence: Pre-computed composite confidence (0-1)
            computed_state: Pre-computed consensus state
            computed_manual_review: Pre-computed manual review flag
        """
        self.run_id = run_id
        self.debate_result = debate_result
        self.resolved_items = resolved_items or []
        self.unresolved_items = unresolved_items or []
        self.overrides = overrides or []
        self.sector = sector
        self.benchmark_available = benchmark_available
        self.facts = facts or {}
        self.hypotheses = hypotheses or []
        # Store pre-computed scores
        self.computed_score = computed_score
        self.computed_confidence = computed_confidence
        self.computed_state = computed_state
        self.computed_manual_review = computed_manual_review
    
    def build_decision(
        self,
        kill_switches: List[KillSwitch] = None,
        audit_bundle: Optional[AuditBundle] = None,
        bull_thesis: str = None,
        bear_thesis: str = None,
    ) -> JudgeDecision:
        """
        Build complete judge decision.
        
        Args:
            kill_switches: Pre-computed kill-switch checklist
            audit_bundle: Pre-computed audit bundle
            bull_thesis: LLM-generated bull thesis (optional)
            bear_thesis: LLM-generated bear thesis (optional)
            
        Returns:
            Complete JudgeDecision
        """
        # Extract scores from debate result OR pre-computed values
        if self.debate_result:
            # Priority 1: Use DebateResult if available
            score = self.debate_result.composite_score
            confidence = self.debate_result.composite_confidence
            state = self.debate_result.consensus_state
            manual_review = self.debate_result.manual_review_required
        elif self.computed_score is not None:
            # Priority 2: Use pre-computed scores from pipeline
            score = self.computed_score
            confidence = self.computed_confidence if self.computed_confidence is not None else 0.5
            state = self.computed_state if self.computed_state is not None else ConsensusState.UNRESOLVED
            manual_review = self.computed_manual_review if self.computed_manual_review is not None else True
        else:
            # Priority 3: Default values (fallback)
            score = 50.0
            confidence = 0.5
            state = ConsensusState.UNRESOLVED
            manual_review = True
        
        # Use provided LLM thesis or generate fallback
        if bull_thesis is None or bear_thesis is None:
            print("     ⚠️ No LLM thesis provided, generating fallback")
            bull_thesis = self._generate_bull_thesis() if bull_thesis is None else bull_thesis
            bear_thesis = self._generate_bear_thesis() if bear_thesis is None else bear_thesis
        
        # Determine conviction
        conviction = self._determine_conviction(score, confidence, state)
        
        # Identify uncertainties
        uncertainties = self._identify_uncertainties(confidence, state)
        
        # Analyze SPOF
        spof = self._analyze_spof()
        
        return JudgeDecision(
            run_id=self.run_id,
            score=score,
            confidence=confidence,
            state=state,
            manual_review_required=manual_review,
            bull_thesis=bull_thesis,
            bear_thesis=bear_thesis,
            conviction=conviction,
            uncertainty_sources=uncertainties,
            spof=spof,
            kill_switches=kill_switches or [],
            overrides_applied=self.overrides,
            audit_bundle=audit_bundle,
        )
    
    def _generate_bull_thesis(self) -> str:
        """
        FALLBACK: Generate bull case thesis using rules.
        Only used when LLM thesis is not provided.
        """
        points = []
        
        # Check for positive facts
        if self.facts.get("revenue_growth_pct", 0) > 0:
            growth = self.facts.get("revenue_growth_pct", 0)
            points.append(f"Revenue growing at {growth:.1f}%")
        
        if self.facts.get("return_on_equity", 0) > 0.15:
            roe = self.facts.get("return_on_equity", 0) * 100
            points.append(f"Strong ROE of {roe:.1f}%")
        
        if self.facts.get("current_ratio", 0) > 2.0:
            points.append("Strong liquidity position")
        
        if self.facts.get("fcf_positive", False):
            points.append("Positive free cash flow generation")
        
        # Check resolved items
        if len(self.resolved_items) > 0 and len(self.unresolved_items) == 0:
            points.append("All debate concerns successfully resolved")
        
        # Default if no points
        if not points:
            points.append("Limited positive catalysts identified")
        
        return "BULL THESIS (FALLBACK): " + "; ".join(points) + "."
    
    def _generate_bear_thesis(self) -> str:
        """
        FALLBACK: Generate bear case thesis using rules.
        Only used when LLM thesis is not provided.
        """
        points = []
        
        # Check for negative facts
        if self.facts.get("debt_to_equity", 0) > 3.0:
            dte = self.facts.get("debt_to_equity", 0)
            points.append(f"High leverage (D/E: {dte:.1f}x)")
        
        if self.facts.get("interest_coverage_ratio", 99) < 1.5:
            icr = self.facts.get("interest_coverage_ratio", 0)
            points.append(f"Weak interest coverage ({icr:.1f}x)")
        
        if self.facts.get("gross_margin_change_pct", 0) < -10:
            points.append("Deteriorating margins")
        
        if self.facts.get("going_concern_flag", False):
            points.append("⚠️ Going concern raised by auditor")
        
        # Check unresolved items
        if len(self.unresolved_items) > 0:
            points.append(f"{len(self.unresolved_items)} unresolved concerns from debate")
        
        # Check overrides
        if self.overrides:
            points.append(f"{len(self.overrides)} correlation overrides applied")
        
        # Default if no points
        if not points:
            points.append("No major risk factors identified")
        
        return "BEAR THESIS (FALLBACK): " + "; ".join(points) + "."
    
    def _determine_conviction(
        self,
        score: float,
        confidence: float,
        state: ConsensusState,
    ) -> ConvictionLevel:
        """
        Determine conviction level.
        
        Story 6.1: Required conviction section.
        
        Logic (with gradient):
        - HIGH: (score >= 90 AND confidence >= 0.7 AND CONSENSUS) OR
                (score >= 80 AND confidence >= 0.8 AND CONSENSUS)
        - MEDIUM: score 50-79 OR lower confidence
        - LOW: score 20-49 OR significant issues
        - VERY_LOW: score < 20 OR UNRESOLVED with low confidence
        """
        if state == ConsensusState.UNRESOLVED and confidence < 0.5:
            return ConvictionLevel.VERY_LOW
        
        if score < 20:
            return ConvictionLevel.VERY_LOW
        
        if score < 50:
            return ConvictionLevel.LOW
        
        # Gradient for HIGH conviction:
        # Very high scores (>= 90) need lower confidence threshold (0.7)
        # High scores (>= 80) need standard confidence threshold (0.8)
        if state == ConsensusState.CONSENSUS:
            if score >= 90 and confidence >= 0.7:
                return ConvictionLevel.HIGH
            if score >= 80 and confidence >= 0.8:
                return ConvictionLevel.HIGH
        
        return ConvictionLevel.MEDIUM
    
    def _identify_uncertainties(
        self,
        confidence: float,
        state: ConsensusState,
    ) -> List[UncertaintySource]:
        """
        Identify sources of uncertainty.
        
        Story 6.1: Required uncertainty section.
        """
        uncertainties = []
        
        # Check data quality
        if self.facts.get("data_quality_score", 1.0) < 0.7:
            uncertainties.append(UncertaintySource.DATA_QUALITY)
        
        # Check debate disagreement
        if state == ConsensusState.WEIGHTED or state == ConsensusState.UNRESOLVED:
            uncertainties.append(UncertaintySource.DEBATE_DISAGREEMENT)
        
        # Check evidence gaps
        evidence_count = sum(
            len(h.get("evidence_refs", [])) 
            for h in self.hypotheses
        )
        if evidence_count < 3:
            uncertainties.append(UncertaintySource.EVIDENCE_GAP)
        
        # Check benchmark availability
        if not self.benchmark_available:
            uncertainties.append(UncertaintySource.BENCHMARK_MISSING)
        
        # Check overrides
        if self.overrides:
            uncertainties.append(UncertaintySource.CORRELATION_OVERRIDE)
        
        # Check unresolved attacks
        if self.unresolved_items:
            uncertainties.append(UncertaintySource.UNRESOLVED_ATTACKS)
        
        return uncertainties
    
    def _analyze_spof(self) -> str:
        """
        Analyze single point of failure.
        
        Story 6.1: Required SPOF section.
        """
        spof_points = []
        
        # Customer concentration
        if self.facts.get("top_customer_revenue_pct", 0) > 30:
            pct = self.facts.get("top_customer_revenue_pct", 0)
            spof_points.append(f"Customer concentration: top customer = {pct:.0f}% of revenue")
        
        # Key person risk
        if self.facts.get("key_person_risk", False):
            spof_points.append("Key person dependency identified")
        
        # Single product dependence
        if self.facts.get("single_product_revenue_pct", 0) > 50:
            pct = self.facts.get("single_product_revenue_pct", 0)
            spof_points.append(f"Single product dependency: {pct:.0f}% of revenue")
        
        # Debt maturity
        if self.facts.get("debt_due_within_year", 0) > self.facts.get("cash", 0):
            spof_points.append("Refinancing risk: debt maturity exceeds cash")
        
        # Going concern
        if self.facts.get("going_concern_flag", False):
            spof_points.append("⚠️ CRITICAL: Going concern qualification")
        
        if not spof_points:
            return "SPOF: No single point of failure identified."
        
        return "SPOF: " + "; ".join(spof_points) + "."
