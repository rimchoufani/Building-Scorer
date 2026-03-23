# scorer/engine.py
"""
Green Building Retrofit Viability Scorer — Main Engine

Architecture: Nonlinear additive model with interaction terms.

Step 1: Compute individual scores (formula-based or literature-normalized)
Step 2: Compute interaction penalties between dependent components
Step 3: Aggregate with category weights
Step 4: Assess data confidence and flag contradictions

This approach acknowledges that buildings are systems where components
interact, while remaining transparent and reproducible (no black boxes).

See scoring_methodology.md for derivation of all scores and penalties.
"""

from typing import Dict, List
from .inputs import BuildingInputs
from .confidence import assess_confidence
from .criteria import (
    # Individual scores
    score_window_wall_ratio,
    score_glazing_quality,
    score_energy_consumption,
    score_insulation_quality,
    score_construction_era,
    score_building_height,
    score_facade_orientation,
    score_pv_compound,
    score_existing_systems,
    score_hvac_type,
    score_shading_orientation,
    score_passive_climate,
    score_material_climate,
    score_building_type,
    score_vegetation,
    score_carbon_emissions,
    # Interaction penalties
    penalty_glazing_wwr,
    penalty_hvac_insulation,
    penalty_era_insulation,
    penalty_orientation_climate,
    penalty_type_height,
    penalty_glass_cold_climate,
)


def calculate_viability_score(building: BuildingInputs) -> Dict:
    """
    Calculate comprehensive green retrofit viability score.
    
    Returns a dict containing:
      - score: 0-100 viability score
      - verdict: human-readable verdict
      - category_breakdown: scores per category
      - interactions: active interaction penalties with explanations
      - hard_fails: fatal issues preventing retrofit
      - recommendations: prioritized action items
      - confidence: data quality assessment
    """
    
    # ===========================================================
    # STEP 1: Individual Scores
    # ===========================================================
    
    # Category 1: Envelope & Energy (30%)
    wwr_score, wwr_fail = score_window_wall_ratio(building)
    glazing_score, _ = score_glazing_quality(building)
    energy_score, _ = score_energy_consumption(building)
    insulation_score, _ = score_insulation_quality(building)
    era_score, _ = score_construction_era(building)
    height_score, _ = score_building_height(building)
    
    # Category 2: Orientation & Solar (20%)
    orientation_score, orientation_fail = score_facade_orientation(building)

    # Category 3: Renewable Access (20%) — PV compound, non-PV systems, HVAC
    pv_score, _      = score_pv_compound(building)
    systems_score, _ = score_existing_systems(building)
    hvac_score, _    = score_hvac_type(building)
    
    # Category 4: Passive Design (15%)
    shading_orientation_score, _ = score_shading_orientation(building)
    passive_climate_score, _     = score_passive_climate(building)
    
    # Category 5: Climate-Design (15%) — includes carbon emissions
    material_score, _ = score_material_climate(building)
    type_score, _ = score_building_type(building)
    vegetation_score, _ = score_vegetation(building)
    carbon_score, _ = score_carbon_emissions(building)
    
    # ===========================================================
    # STEP 2: Interaction Penalties
    # ===========================================================
    # These capture emergent effects that additive scoring misses.
    # Each penalty is research-backed and applied to the relevant category.
    
    interactions = []
    
    # Glazing × WWR → affects envelope category
    p_glazing_wwr, msg = penalty_glazing_wwr(building)
    if p_glazing_wwr > 0:
        interactions.append({
            "name": "glazing_wwr",
            "penalty": round(p_glazing_wwr, 3),
            "affects": "envelope_energy",
            "message": msg,
            "source": "Goia 2016",
        })
    
    # HVAC × Insulation → affects envelope category
    p_hvac_ins, msg = penalty_hvac_insulation(building)
    if p_hvac_ins > 0:
        interactions.append({
            "name": "hvac_insulation",
            "penalty": round(p_hvac_ins, 3),
            "affects": "envelope_energy",
            "message": msg,
            "source": "Carroll et al. 2020",
        })
    
    # Era × Insulation → affects envelope category (credibility)
    p_era_ins, msg = penalty_era_insulation(building)
    if p_era_ins > 0:
        interactions.append({
            "name": "era_insulation",
            "penalty": round(p_era_ins, 3),
            "affects": "envelope_energy",
            "message": msg,
            "source": "Yun et al. 2024",
        })
    
    # Orientation × Climate → affects orientation category
    p_orient_clim, msg = penalty_orientation_climate(building)
    if p_orient_clim > 0:
        interactions.append({
            "name": "orientation_climate",
            "penalty": round(p_orient_clim, 3),
            "affects": "orientation_solar",
            "message": msg,
            "source": "Goia 2016, Chi et al. 2020",
        })

    # Building Type × Height → affects envelope category (Rule 2)
    p_type_height, msg = penalty_type_height(building)
    if p_type_height > 0:
        interactions.append({
            "name": "type_height",
            "penalty": round(p_type_height, 3),
            "affects": "envelope_energy",
            "message": msg,
            "source": "Post-Grenfell occupied building retrofit regulations",
        })

    # Glass facade × Cold climate → affects climate-design category (Rule 9)
    p_glass_cold, msg = penalty_glass_cold_climate(building)
    if p_glass_cold > 0:
        interactions.append({
            "name": "glass_cold_climate",
            "penalty": round(p_glass_cold, 3),
            "affects": "climate_design",
            "message": msg,
            "source": "Building physics fundamentals",
        })
    
    # ===========================================================
    # STEP 3: Category Aggregation with Penalties
    # ===========================================================
    
    # Envelope & Energy (30%)
    # Sub-weights: WWR 0.20, Glazing 0.20, Energy 0.25, Insulation 0.15, Era 0.10, Height 0.10
    envelope_penalty = p_glazing_wwr + p_hvac_ins + p_era_ins + p_type_height

    category1 = (
        wwr_score        * 0.20 +
        glazing_score    * 0.20 +
        energy_score     * 0.25 +
        insulation_score * 0.15 +
        era_score        * 0.10 +
        height_score     * 0.10
        - envelope_penalty
    ) * 100
    category1 = max(0.0, category1)
    
    # Orientation & Solar (18%)
    category2 = (orientation_score - p_orient_clim) * 100
    category2 = max(0.0, category2)
    
    # Renewable Access (17%) — PV compound 0.40, non-PV systems 0.35, HVAC 0.25
    category3 = (pv_score * 0.40 + systems_score * 0.35 + hvac_score * 0.25) * 100

    # Passive Design (15%) — shading×orientation 60%, passive climate 40%
    category4 = (shading_orientation_score * 0.60 + passive_climate_score * 0.40) * 100

    # Climate-Design (15%) — material 35%, type 20%, vegetation 15%, carbon 30%
    # Penalty: glass × cold climate (Rule 9)
    # Bonus: green roof +0.10 (Rule 10 — insulation + environmental value beyond PV suitability)
    green_roof_bonus = 0.10 if building.roof_type == "green" else 0.0
    category5 = (
        material_score    * 0.35 +
        type_score        * 0.20 +
        vegetation_score  * 0.15 +
        carbon_score      * 0.30
        - p_glass_cold
        + green_roof_bonus
    ) * 100
    category5 = max(0.0, min(100.0, category5))

    # Final weighted score
    final_score = (
        category1 * 0.30 +
        category2 * 0.20 +
        category3 * 0.20 +
        category4 * 0.15 +
        category5 * 0.15
    )
    
    # ===========================================================
    # Hard Fails
    # ===========================================================
    hard_fails = []
    if wwr_fail:
        hard_fails.append(wwr_fail)
    if orientation_fail:
        hard_fails.append(orientation_fail)

    # Compound Rule 5: High WWR on tall building = curtain wall system
    # Neither WWR nor facade material can realistically change → rebuilding territory
    if (building.window_wall_ratio is not None and building.window_wall_ratio > 0.50
            and building.building_height_m is not None and building.building_height_m > 20):
        hard_fails.append(
            f"WWR {building.window_wall_ratio:.2f} on a {building.building_height_m:.0f}m building — "
            "curtain wall system: facade cannot realistically change without full reconstruction"
        )

    if hard_fails:
        final_score = min(final_score, 30)
    
    # ===========================================================
    # Verdict
    # ===========================================================
    if hard_fails:
        verdict = "REBUILDING RECOMMENDED — STRUCTURAL LIMITATIONS"
    elif final_score >= 75:
        verdict = "HIGH VIABILITY"
    elif final_score >= 50:
        verdict = "MEDIUM VIABILITY"
    else:
        verdict = "LOW VIABILITY"
    
    # ===========================================================
    # STEP 4: Data Confidence Assessment
    # ===========================================================
    confidence = assess_confidence(building)
    
    # ===========================================================
    # Recommendations
    # ===========================================================
    recommendations = _generate_recommendations(
        building=building,
        final_score=final_score,
        hard_fails=hard_fails,
        insulation_score=insulation_score,
        glazing_score=glazing_score,
        energy_score=energy_score,
        carbon_score=carbon_score,
        material_score=material_score,
        wwr_score=wwr_score,
        pv_score=pv_score,
        hvac_score=hvac_score,
        interactions=interactions,
    )
    
    # ===========================================================
    # Build result
    # ===========================================================
    return {
        "score": round(final_score, 1),
        "verdict": verdict,
        "category_breakdown": {
            "envelope_energy":    round(category1, 1),
            "orientation_solar":  round(category2, 1),
            "renewable_access":   round(category3, 1),
            "passive_design":      round(category4, 1),
            "climate_design":     round(category5, 1),
        },
        "interactions": interactions,
        "hard_fails": hard_fails,
        "recommendations": recommendations,
        "confidence": confidence,
    }


def _generate_recommendations(
    building, final_score, hard_fails,
    insulation_score, glazing_score, energy_score,
    carbon_score, material_score, wwr_score,
    pv_score, hvac_score,
    interactions,
) -> List[str]:
    """Generate prioritized, research-cited recommendations."""
    
    recommendations = []
    
    if hard_fails:
        recommendations.append(
            "Building requires fundamental structural changes beyond typical retrofit scope"
        )
        recommendations.append(
            "Consider rebuilding instead of full retrofit"
        )
        return recommendations
    
    # Interaction-driven recommendations (highest priority — system-level issues)
    for interaction in interactions:
        if interaction["name"] == "hvac_insulation":
            recommendations.append(
                "PRIORITY: Insulate before relying on heat pump — "
                "COP drops from 2.8 to 1.2-1.4 in uninsulated buildings (Carroll et al. 2020)"
            )
        if interaction["name"] == "glazing_wwr" and interaction["penalty"] > 0.10:
            recommendations.append(
                "PRIORITY: Upgrade glazing or reduce window area — "
                "poor glass + high WWR causes disproportionate heat loss"
            )
    
    # Component-level recommendations
    if insulation_score < 0.60:
        recommendations.append(
            "Upgrade insulation — even 40mm retrofit achieves ~81% of max savings (ASBP 2025)"
        )
    
    if glazing_score < 0.52:
        recommendations.append(
            "Upgrade glazing to at least double low-E (U≈1.5 W/m²K)"
        )
    
    if energy_score < 0.5:
        recommendations.append(
            "Reduce energy consumption toward 100 kWh/m²·yr target"
        )
    
    if not building.has_pv_panels and pv_score >= 0.55:
        recommendations.append(
            "Install rooftop solar PV — orientation and roof type make this the highest-return retrofit"
        )
    
    if wwr_score < 0.7 and building.window_wall_ratio and building.window_wall_ratio < 0.20:
        recommendations.append(
            "Consider improving window area for better daylighting"
        )
    
    if material_score < 0.5:
        recommendations.append(
            "Add external insulation or shading to mitigate material-climate mismatch"
        )
    
    if carbon_score < 0.5:
        recommendations.append(
            "Reduce operational carbon toward 20 kgCO₂/m²·yr target"
        )
    
    if hvac_score < 0.43 and insulation_score >= 0.60:
        # Only recommend heat pump if insulation is adequate
        recommendations.append(
            "Install heat pump — building insulation supports efficient operation"
        )
    elif hvac_score < 0.43 and insulation_score < 0.60:
        recommendations.append(
            "Upgrade insulation FIRST, then install heat pump for maximum benefit"
        )
    
    if not recommendations:
        if final_score >= 75:
            recommendations.append("Building already performs well — focus on maintenance")
        else:
            recommendations.append("Consider comprehensive energy audit for specific improvements")
    
    return recommendations
