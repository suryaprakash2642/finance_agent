"""
Kill-Switch Generator (judge.v1)

EPIC 6: Executive Summary Judge
Story 6.2: Kill-Switch Monitoring Checklist

This module generates leading indicators mapped to failure modes.
"""

from typing import Any, Dict, List, Optional

from .models import KillSwitch, KillSwitchStatus


# ============================================================================
# FAILURE MODE MAPPINGS
# ============================================================================

FAILURE_MODES: Dict[str, Dict[str, Any]] = {
    "liquidity_crisis": {
        "indicator": "quick_ratio",
        "threshold": 0.5,
        "direction": "below",
        "warning_buffer": 0.2,
        "monitoring_note": "Monitor weekly; below 0.5 indicates severe liquidity stress",
    },
    "debt_spiral": {
        "indicator": "interest_coverage_ratio",
        "threshold": 1.0,
        "direction": "below",
        "warning_buffer": 0.5,
        "monitoring_note": "Below 1.0 means unable to cover interest from operations",
    },
    "leverage_blowup": {
        "indicator": "debt_to_equity",
        "threshold": 5.0,
        "direction": "above",
        "warning_buffer": 1.0,
        "monitoring_note": "Extreme leverage; equity cushion minimal",
    },
    "insolvency_risk": {
        "indicator": "altman_z_score",
        "threshold": 1.2,
        "direction": "below",
        "warning_buffer": 0.6,
        "monitoring_note": "Z < 1.2 indicates high bankruptcy probability within 2 years",
    },
    "working_capital_squeeze": {
        "indicator": "working_capital_ratio",
        "threshold": 0.0,
        "direction": "below",
        "warning_buffer": 0.2,
        "monitoring_note": "Negative working capital creates operational stress",
    },
    "margin_collapse": {
        "indicator": "gross_margin",
        "threshold": 0.10,
        "direction": "below",
        "warning_buffer": 0.05,
        "monitoring_note": "Sub-10% gross margin unsustainable for most businesses",
    },
    "cash_burn": {
        "indicator": "cash_runway_months",
        "threshold": 6.0,
        "direction": "below",
        "warning_buffer": 6.0,
        "monitoring_note": "Less than 6 months runway requires immediate action",
    },
    "audit_qualification": {
        "indicator": "audit_qualified",
        "threshold": 0.5,  # Boolean treated as 0/1
        "direction": "above",
        "warning_buffer": 0.0,
        "monitoring_note": "Qualified audit opinion signals material issues",
    },
}


class KillSwitchGenerator:
    """
    Generate kill-switch monitoring checklist.
    
    Story 6.2: Leading indicators mapped to failure modes.
    
    Maps financial metrics to potential failure modes and determines
    status (safe/warning/triggered) for each indicator.
    
    Example:
        >>> generator = KillSwitchGenerator()
        >>> checklist = generator.generate_checklist(facts)
        >>> for ks in checklist:
        ...     print(ks.to_display_string())
    """
    
    def __init__(
        self,
        failure_modes: Dict[str, Dict] = None,
    ):
        """
        Initialize generator.
        
        Args:
            failure_modes: Custom failure mode mappings (default: FAILURE_MODES)
        """
        self.failure_modes = failure_modes or FAILURE_MODES
    
    def generate_checklist(
        self,
        facts: Dict[str, Any],
        include_missing: bool = False,
    ) -> List[KillSwitch]:
        """
        Generate kill-switch checklist from facts.
        
        Args:
            facts: Dictionary of fact_key -> value
            include_missing: Include indicators not in facts
            
        Returns:
            List of KillSwitch indicators
        """
        checklist = []
        
        for mode_name, mode_config in self.failure_modes.items():
            indicator = mode_config["indicator"]
            threshold = mode_config["threshold"]
            direction = mode_config["direction"]
            warning_buffer = mode_config.get("warning_buffer", 0)
            note = mode_config.get("monitoring_note", "")
            
            # Get current value
            current_value = facts.get(indicator)
            
            # Skip if missing and not including missing
            if current_value is None:
                if include_missing:
                    checklist.append(KillSwitch(
                        indicator=indicator,
                        failure_mode=mode_name,
                        current_value=None,
                        threshold=threshold,
                        direction=direction,
                        status=KillSwitchStatus.WARNING,
                        monitoring_note=f"[DATA MISSING] {note}",
                    ))
                continue
            
            # Handle boolean values
            if isinstance(current_value, bool):
                current_value = 1.0 if current_value else 0.0
            
            # Determine status
            status = self._check_status(
                current_value, threshold, direction, warning_buffer
            )
            
            checklist.append(KillSwitch(
                indicator=indicator,
                failure_mode=mode_name,
                current_value=current_value,
                threshold=threshold,
                direction=direction,
                status=status,
                monitoring_note=note,
            ))
        
        # Sort by status (triggered first, then warning, then safe)
        status_order = {
            KillSwitchStatus.TRIGGERED: 0,
            KillSwitchStatus.WARNING: 1,
            KillSwitchStatus.SAFE: 2,
        }
        checklist.sort(key=lambda k: status_order[k.status])
        
        return checklist
    
    def _check_status(
        self,
        value: float,
        threshold: float,
        direction: str,
        warning_buffer: float,
    ) -> KillSwitchStatus:
        """
        Check status of an indicator.
        
        Args:
            value: Current value
            threshold: Trigger threshold
            direction: "below" or "above"
            warning_buffer: Buffer for warning status
            
        Returns:
            KillSwitchStatus
        """
        if direction == "below":
            # Triggered when value < threshold
            if value < threshold:
                return KillSwitchStatus.TRIGGERED
            # Warning when value < threshold + buffer
            if value < threshold + warning_buffer:
                return KillSwitchStatus.WARNING
            return KillSwitchStatus.SAFE
        else:  # above
            # Triggered when value > threshold
            if value > threshold:
                return KillSwitchStatus.TRIGGERED
            # Warning when value > threshold - buffer
            if value > threshold - warning_buffer:
                return KillSwitchStatus.WARNING
            return KillSwitchStatus.SAFE
    
    def get_triggered(
        self,
        facts: Dict[str, Any],
    ) -> List[KillSwitch]:
        """Get only triggered kill-switches."""
        checklist = self.generate_checklist(facts)
        return [k for k in checklist if k.status == KillSwitchStatus.TRIGGERED]
    
    def get_warnings(
        self,
        facts: Dict[str, Any],
    ) -> List[KillSwitch]:
        """Get only warning kill-switches."""
        checklist = self.generate_checklist(facts)
        return [k for k in checklist if k.status == KillSwitchStatus.WARNING]
    
    def format_checklist(
        self,
        facts: Dict[str, Any],
    ) -> str:
        """Format checklist as readable string."""
        checklist = self.generate_checklist(facts)
        
        if not checklist:
            return "Kill-Switch Checklist: No indicators available"
        
        lines = ["Kill-Switch Monitoring Checklist:"]
        
        triggered = [k for k in checklist if k.status == KillSwitchStatus.TRIGGERED]
        warnings = [k for k in checklist if k.status == KillSwitchStatus.WARNING]
        safe = [k for k in checklist if k.status == KillSwitchStatus.SAFE]
        
        if triggered:
            lines.append(f"\n⚠️ TRIGGERED ({len(triggered)}):")
            for k in triggered:
                lines.append(f"  {k.to_display_string()}")
        
        if warnings:
            lines.append(f"\n⚡ WARNING ({len(warnings)}):")
            for k in warnings:
                lines.append(f"  {k.to_display_string()}")
        
        if safe:
            lines.append(f"\n✓ SAFE ({len(safe)}):")
            for k in safe:
                lines.append(f"  {k.to_display_string()}")
        
        return "\n".join(lines)
