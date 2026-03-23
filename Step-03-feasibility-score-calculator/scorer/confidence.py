# scorer/confidence.py
"""
Data confidence assessment and contradiction detection.

Buildings are complex systems. A score is only as reliable as the data
behind it. This module quantifies:
  1. Data completeness — how many fields are provided
  2. Data plausibility — do the inputs contradict each other
  3. Sensitivity — which missing/uncertain fields matter most

This addresses the core expert critique of rule-based scorers:
"How do you handle uncertainty and bad data?"
"""

from typing import Dict, List, Tuple, Optional
from .inputs import BuildingInputs
from .weights import ERA_U_VALUES, INSULATION_U_VALUES


# ═══════════════════════════════════════════════════════════════
# DATA COMPLETENESS
# ═══════════════════════════════════════════════════════════════

# Fields grouped by importance to scoring accuracy
HIGH_IMPACT_FIELDS = [
    "window_wall_ratio",
    "glazing_type",
    "insulation_type",
    "predicted_energy_kwh_m2",
    "year_built",
    "climate_zone",
]

MEDIUM_IMPACT_FIELDS = [
    "facade_material",
    "facade_orientation",
    "shading_coverage",
    "hvac_type",
    "predicted_carbon_kgco2_m2",
    "roof_type",
    "building_type",
    "building_height_m",
]

LOW_IMPACT_FIELDS = [
    "has_vegetation",
    "has_pv_panels",
    "has_rainwater_harvesting",
    "has_smart_systems",
]


def compute_data_completeness(building: BuildingInputs) -> Dict:
    """
    Compute a data completeness score (0–1) weighted by field importance.
    
    High-impact fields contribute 3× more than low-impact fields.
    Returns both the overall score and a list of missing critical fields.
    """
    missing_high = []
    missing_medium = []
    missing_low = []
    
    for field in HIGH_IMPACT_FIELDS:
        if getattr(building, field) is None:
            missing_high.append(field)
    
    for field in MEDIUM_IMPACT_FIELDS:
        if getattr(building, field) is None:
            missing_medium.append(field)
    
    for field in LOW_IMPACT_FIELDS:
        if getattr(building, field) is None:
            missing_low.append(field)
    
    # Weighted completeness
    total_weight = len(HIGH_IMPACT_FIELDS) * 3 + len(MEDIUM_IMPACT_FIELDS) * 2 + len(LOW_IMPACT_FIELDS) * 1
    filled_weight = (
        (len(HIGH_IMPACT_FIELDS) - len(missing_high)) * 3 +
        (len(MEDIUM_IMPACT_FIELDS) - len(missing_medium)) * 2 +
        (len(LOW_IMPACT_FIELDS) - len(missing_low)) * 1
    )
    
    completeness = filled_weight / total_weight if total_weight > 0 else 0.0
    
    return {
        "completeness_score": round(completeness, 2),
        "missing_critical": missing_high,
        "missing_moderate": missing_medium,
        "missing_minor": missing_low,
        "total_fields": len(HIGH_IMPACT_FIELDS) + len(MEDIUM_IMPACT_FIELDS) + len(LOW_IMPACT_FIELDS),
        "fields_provided": (
            len(HIGH_IMPACT_FIELDS) - len(missing_high) +
            len(MEDIUM_IMPACT_FIELDS) - len(missing_medium) +
            len(LOW_IMPACT_FIELDS) - len(missing_low)
        ),
    }


# ═══════════════════════════════════════════════════════════════
# CONTRADICTION DETECTION
# ═══════════════════════════════════════════════════════════════

def detect_contradictions(building: BuildingInputs) -> List[Dict]:
    """
    Flag input combinations that are physically implausible.
    
    Each contradiction has:
      - fields: which inputs conflict
      - severity: "warning" or "error"
      - message: human-readable explanation
      - source: research basis for the flag
    """
    contradictions = []
    
    # 1. Era vs glazing: triple low-E didn't exist before ~2000
    if (building.year_built is not None and building.glazing_type is not None):
        if building.year_built < 1990 and building.glazing_type in ("triple_low_e", "triple_clear"):
            contradictions.append({
                "fields": ["year_built", "glazing_type"],
                "severity": "warning",
                "message": (
                    f"Building from {building.year_built} with {building.glazing_type} glazing — "
                    f"triple glazing was not commercially common before ~2000. "
                    f"Were windows retrofitted?"
                ),
                "source": "EN 673 glazing standards history",
            })
        if building.year_built < 1970 and building.glazing_type == "double_low_e":
            contradictions.append({
                "fields": ["year_built", "glazing_type"],
                "severity": "warning",
                "message": (
                    f"Building from {building.year_built} with double low-E — "
                    f"low-E coatings were not commercially available until the 1980s. "
                    f"Were windows retrofitted?"
                ),
                "source": "LBNL glazing technology timeline",
            })
    
    # 2. Era vs insulation: high insulation in pre-1970 without retrofit is implausible
    if (building.year_built is not None and building.insulation_type is not None):
        if building.year_built < 1970 and building.insulation_type == "high":
            contradictions.append({
                "fields": ["year_built", "insulation_type"],
                "severity": "warning",
                "message": (
                    f"Building from {building.year_built} claims 'high' insulation — "
                    f"pre-1970 construction typically has U>1.3 W/m²K. "
                    f"Has the building been retrofitted?"
                ),
                "source": "EU Building Stock Observatory; Yun et al. 2024",
            })
    
    # 3. Energy vs insulation: low energy consumption with no insulation is suspicious
    if (building.predicted_energy_kwh_m2 is not None and building.insulation_type is not None):
        if building.predicted_energy_kwh_m2 < 80 and building.insulation_type == "none":
            contradictions.append({
                "fields": ["predicted_energy_kwh_m2", "insulation_type"],
                "severity": "error",
                "message": (
                    f"Energy consumption of {building.predicted_energy_kwh_m2} kWh/m² "
                    f"is unlikely with no insulation. Check data sources."
                ),
                "source": "ASBP 2025: uninsulated walls U≈2.0 → high energy loss",
            })
    
    # 4. HVAC vs insulation: heat pump with no insulation = poor real-world COP
    if (building.hvac_type is not None and building.insulation_type is not None):
        if building.hvac_type == "heat_pump" and building.insulation_type == "none":
            contradictions.append({
                "fields": ["hvac_type", "insulation_type"],
                "severity": "warning",
                "message": (
                    "Heat pump installed in uninsulated building — "
                    "real-world COP will be 1.2–1.4 instead of rated 2.8. "
                    "Insulation retrofit is prerequisite for heat pump efficiency."
                ),
                "source": "Carroll et al. 2020: 'Heat pumps are only efficient in well insulated buildings'",
            })
    
    # 5. Glass facade + cold climate = extreme energy penalty
    if (building.facade_material is not None and building.climate_zone is not None):
        if building.facade_material == "glass" and building.climate_zone == "cold":
            contradictions.append({
                "fields": ["facade_material", "climate_zone"],
                "severity": "warning",
                "message": (
                    "Glass curtain wall in cold climate — "
                    "extreme heat loss regardless of glazing quality."
                ),
                "source": "Building physics fundamentals",
            })
    
    # 6. WWR sanity check
    if building.window_wall_ratio is not None:
        if building.window_wall_ratio > 0.90:
            contradictions.append({
                "fields": ["window_wall_ratio"],
                "severity": "error",
                "message": (
                    f"WWR of {building.window_wall_ratio:.2f} exceeds 0.90 — "
                    f"structurally implausible for most building types."
                ),
                "source": "Architectural engineering constraints",
            })
    
    return contradictions


# ═══════════════════════════════════════════════════════════════
# OVERALL DATA CONFIDENCE
# ═══════════════════════════════════════════════════════════════

def assess_confidence(building: BuildingInputs) -> Dict:
    """
    Combine completeness and contradiction checks into an overall
    confidence assessment.
    
    Returns:
        confidence_score: 0–1 (1 = high confidence in scoring accuracy)
        confidence_label: "HIGH", "MODERATE", "LOW"
        completeness: detailed completeness info
        contradictions: list of detected contradictions
    """
    completeness = compute_data_completeness(building)
    contradictions = detect_contradictions(building)
    
    # Start with completeness score
    confidence = completeness["completeness_score"]
    
    # Penalize for contradictions
    error_count = sum(1 for c in contradictions if c["severity"] == "error")
    warning_count = sum(1 for c in contradictions if c["severity"] == "warning")
    
    contradiction_penalty = error_count * 0.15 + warning_count * 0.05
    confidence = max(0.0, confidence - contradiction_penalty)
    
    # Label
    if confidence >= 0.80 and error_count == 0:
        label = "HIGH"
    elif confidence >= 0.55 and error_count == 0:
        label = "MODERATE"
    else:
        label = "LOW"
    
    return {
        "confidence_score": round(confidence, 2),
        "confidence_label": label,
        "completeness": completeness,
        "contradictions": contradictions,
    }
