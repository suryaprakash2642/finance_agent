"""
Base Scoring Module

Provides common scoring infrastructure for all analysis types.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Any, Optional, Tuple


class Grade(str, Enum):
    """Letter grades for scores."""
    A = "A"  # 80-100: Excellent
    B = "B"  # 60-79: Good
    C = "C"  # 40-59: Fair
    D = "D"  # 20-39: Poor
    F = "F"  # 0-19: Critical


class MetricDirection(str, Enum):
    """Indicates whether higher or lower values are better."""
    HIGHER_IS_BETTER = "higher_is_better"
    LOWER_IS_BETTER = "lower_is_better"


@dataclass
class MetricThreshold:
    """Threshold configuration for a single metric."""
    green: float  # Best threshold
    yellow: float  # Good threshold
    orange: float  # Warning threshold
    direction: MetricDirection = MetricDirection.HIGHER_IS_BETTER
    
    def score(self, value: Optional[float]) -> int:
        """Score a metric value (0-3 points)."""
        if value is None:
            return 1  # Neutral score for missing data
        
        if self.direction == MetricDirection.HIGHER_IS_BETTER:
            if value >= self.green:
                return 3
            elif value >= self.yellow:
                return 2
            elif value >= self.orange:
                return 1
            else:
                return 0
        else:  # LOWER_IS_BETTER
            if value <= self.green:
                return 3
            elif value <= self.yellow:
                return 2
            elif value <= self.orange:
                return 1
            else:
                return 0


@dataclass
class MetricScore:
    """Score for a single metric."""
    name: str
    value: Optional[float]
    points: int  # 0-3
    max_points: int = 3
    color: str = ""  # green/yellow/orange/red
    
    def __post_init__(self):
        colors = {3: "green", 2: "yellow", 1: "orange", 0: "red"}
        self.color = colors.get(self.points, "gray")


@dataclass
class DimensionScore:
    """Score for a scoring dimension (group of metrics)."""
    name: str
    weight: float  # 0.0-1.0
    metrics: List[MetricScore]
    score: float = 0.0  # 0-100
    
    def __post_init__(self):
        if self.metrics:
            total_points = sum(m.points for m in self.metrics)
            max_points = sum(m.max_points for m in self.metrics)
            self.score = (total_points / max_points * 100) if max_points > 0 else 0


@dataclass
class ScoringResult:
    """Complete scoring result for an analysis."""
    analysis_type: str
    dimensions: List[DimensionScore]
    composite_score: float = 0.0
    grade: Grade = Grade.C
    
    def __post_init__(self):
        # Calculate weighted composite score
        if self.dimensions:
            self.composite_score = sum(
                d.score * d.weight for d in self.dimensions
            )
        self.grade = self._get_grade(self.composite_score)
    
    @staticmethod
    def _get_grade(score: float) -> Grade:
        """Convert numeric score to letter grade."""
        if score >= 80:
            return Grade.A
        elif score >= 60:
            return Grade.B
        elif score >= 40:
            return Grade.C
        elif score >= 20:
            return Grade.D
        else:
            return Grade.F
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "analysis_type": self.analysis_type,
            "composite_score": round(self.composite_score, 1),
            "grade": self.grade.value,
            "dimensions": [
                {
                    "name": d.name,
                    "score": round(d.score, 1),
                    "weight": d.weight,
                    "metrics": [
                        {
                            "name": m.name,
                            "value": round(m.value, 4) if m.value is not None else None,
                            "points": m.points,
                            "color": m.color,
                        }
                        for m in d.metrics
                    ]
                }
                for d in self.dimensions
            ]
        }
    
    def to_markdown(self) -> str:
        """Generate markdown representation of scores."""
        lines = [
            "## Deterministic Score",
            "",
            f"**Overall Score**: {self.composite_score:.1f}/100 ({self.grade.value})",
            "",
            "| Dimension | Score | Weight | Grade |",
            "|-----------|-------|--------|-------|",
        ]
        
        for d in self.dimensions:
            grade = ScoringResult._get_grade(d.score)
            lines.append(f"| {d.name} | {d.score:.1f} | {d.weight:.0%} | {grade.value} |")
        
        lines.append("")
        lines.append("### Metric Details")
        lines.append("")
        
        for d in self.dimensions:
            lines.append(f"**{d.name}**")
            lines.append("")
            lines.append("| Metric | Value | Score |")
            lines.append("|--------|-------|-------|")
            for m in d.metrics:
                val_str = f"{m.value:.4f}" if m.value is not None else "N/A"
                color_emoji = {"green": "🟢", "yellow": "🟡", "orange": "🟠", "red": "🔴"}.get(m.color, "⚪")
                lines.append(f"| {m.name} | {val_str} | {color_emoji} {m.points}/3 |")
            lines.append("")
        
        return "\n".join(lines)


class BaseScorer(ABC):
    """
    Base class for all analysis scorers.
    
    Subclasses must implement:
    - get_dimensions(): Define scoring dimensions and metrics
    - get_thresholds(): Define thresholds for each metric
    """
    
    @property
    @abstractmethod
    def analysis_type(self) -> str:
        """Return analysis type identifier."""
        pass
    
    @abstractmethod
    def get_dimensions(self) -> Dict[str, Tuple[float, List[str]]]:
        """
        Return dimension configuration.
        
        Returns:
            Dict mapping dimension_name -> (weight, [metric_names])
        """
        pass
    
    @abstractmethod
    def get_thresholds(self) -> Dict[str, MetricThreshold]:
        """
        Return thresholds for each metric.
        
        Returns:
            Dict mapping metric_name -> MetricThreshold
        """
        pass
    
    def score(self, facts: Dict[str, Any]) -> ScoringResult:
        """
        Compute scores for given facts.
        
        Args:
            facts: Dictionary of metric_name -> value
            
        Returns:
            ScoringResult with dimension and composite scores
        """
        dimensions = self.get_dimensions()
        thresholds = self.get_thresholds()
        
        dimension_scores = []
        
        for dim_name, (weight, metrics) in dimensions.items():
            metric_scores = []
            
            for metric_name in metrics:
                value = facts.get(metric_name)
                threshold = thresholds.get(metric_name)
                
                if threshold:
                    points = threshold.score(value)
                else:
                    # Default scoring for metrics without explicit thresholds
                    points = 2 if value is not None else 1
                
                metric_scores.append(MetricScore(
                    name=metric_name,
                    value=value,
                    points=points,
                ))
            
            dimension_scores.append(DimensionScore(
                name=dim_name,
                weight=weight,
                metrics=metric_scores,
            ))
        
        return ScoringResult(
            analysis_type=self.analysis_type,
            dimensions=dimension_scores,
        )
