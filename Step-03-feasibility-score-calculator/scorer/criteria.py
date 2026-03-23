# scorer/criteria.py
"""
Scoring criteria for individual building dimensions.

Each function returns a score (0–1) and an optional failure message.
Scores are derived from:
  - Group 1 (formula-based): traceable to physical metrics
  - Group 2 (literature-normalized): traceable to comparative studies
See scoring_methodology.md for full derivations.
"""

from typing import Tuple, Optional
from .inputs import BuildingInputs
from .weights import (
    THRESHOLDS,
    ORIENTATION_SCORES,
    INSULATION_SCORES,
    INSULATION_U_VALUES,
    HVAC_SCORES,
    HVAC_COP_VALUES,
    HVAC_COP_BEST,
    HVAC_BASE_OFFSET,
    ROOF_PV_SCORES,
    MATERIAL_CLIMATE_SCORES,
    BUILDING_TYPE_SCORES,
    GLAZING_SCORES,
    GLAZING_SCORE_DEFAULT,
    GLAZING_U_VALUES,
    GLAZING_U_REF,
    ERA_SCORES,
    WALL_U_REF,
)


# ═══════════════════════════════════════════════════════════════
# HELPER FUNCTION
# ═══════════════════════════════════════════════════════════════

def normalize(value: Optional[float], good: float, bad: float) -> float:
    """
    Linear interpolation: convert value to 0-1 score.
    Formula: score = (bad − value) / (bad − good), clamped to [0, 1].
    """
    if value is None:
        return 0.0
    score = (bad - value) / (bad - good)
    return max(0.0, min(1.0, score))


# ═══════════════════════════════════════════════════════════════
# CATEGORY 1: ENVELOPE & ENERGY PERFORMANCE
# ═══════════════════════════════════════════════════════════════

def score_window_wall_ratio(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score window-wall ratio with building-type-aware ideal ranges and hard fail limits.

    Research: Goia 2016 (Solar Energy 132, Tables 6-9)
    Hard fail derived from U×WWR product ≈ 3.0 (see methodology §3.1)

    Building-type ideal ranges:
      Residential  (default): 0.20–0.40, hard fail per glazing type (base table)
      Commercial:             0.30–0.55, hard fail limits +0.10 per glazing type
      Institutional:          0.20–0.45, hard fail limits +0.05 per glazing type
      Industrial:             0.05–0.15, hard fail fixed at 0.35 (any glazing)
    """
    wwr     = building.window_wall_ratio
    glazing = building.glazing_type
    btype   = building.building_type

    if wwr is None:
        return 0.0, None

    BASE_HARD_FAIL = {
        "triple_low_e":  0.80,
        "triple_clear":  0.75,
        "double_low_e":  0.70,
        "double_clear":  0.60,
        "single_tinted": 0.55,
        "single":        0.50,
    }

    if btype == "industrial":
        hard_fail_limit = 0.35
        ideal_min, ideal_max = 0.05, 0.15
        if wwr > hard_fail_limit:
            return 0.0, (
                f"WWR {wwr:.2f} exceeds 0.35 for industrial building — "
                "excessive glazing for building function"
            )

    elif btype == "commercial":
        hf = {k: v + 0.10 for k, v in BASE_HARD_FAIL.items()}
        hard_fail_limit = hf.get(glazing, THRESHOLDS["wwr_hard_fail"] + 0.10)
        ideal_min, ideal_max = 0.30, 0.55
        if wwr > hard_fail_limit:
            return 0.0, (
                f"WWR {wwr:.2f} exceeds {hard_fail_limit:.2f} for commercial building "
                f"({glazing or 'unknown'} glazing) — facade intervention required"
            )

    elif btype == "institutional":
        hf = {k: v + 0.05 for k, v in BASE_HARD_FAIL.items()}
        hard_fail_limit = hf.get(glazing, THRESHOLDS["wwr_hard_fail"] + 0.05)
        ideal_min, ideal_max = 0.20, 0.45
        if wwr > hard_fail_limit:
            return 0.0, (
                f"WWR {wwr:.2f} exceeds {hard_fail_limit:.2f} for institutional building "
                f"({glazing or 'unknown'} glazing) — facade intervention required"
            )

    else:  # residential (default, also covers None)
        hard_fail_limit = BASE_HARD_FAIL.get(glazing, THRESHOLDS["wwr_hard_fail"])
        ideal_min, ideal_max = 0.20, 0.40
        if wwr > hard_fail_limit:
            return 0.0, (
                f"WWR {wwr:.2f} exceeds {hard_fail_limit:.2f} for residential building "
                f"({glazing or 'unknown'} glazing) — facade intervention required"
            )

    if ideal_min <= wwr <= ideal_max:
        return 1.0, None
    elif wwr < ideal_min:
        score = 0.5 + (wwr / ideal_min) * 0.5
        return score, None
    else:
        score = 1.0 - ((wwr - ideal_max) / (hard_fail_limit - ideal_max))
        return max(0.0, score), None


def score_glazing_quality(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score glazing type. Formula: score = 1 − (U / 5.8)
    Sources: EN 673, ASHRAE Fundamentals, Goia 2016

    Floor: 0.10 for pre-1919 buildings (hard-to-change — historic fabric constraints),
           0.25 for all others (easily changeable parameter).
    """
    glazing = building.glazing_type
    if glazing is None:
        return GLAZING_SCORE_DEFAULT, None
    score = GLAZING_SCORES.get(glazing, GLAZING_SCORE_DEFAULT)
    # Apply floor based on retrofit difficulty
    year = building.year_built
    floor = 0.10 if (year is not None and year < 1919) else 0.25
    return max(score, floor), None


def score_energy_consumption(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score predicted energy consumption.
    Formula: score = (200 − E) / 150
    Sources: EPBD NZEB definition, Diakaki et al. 2007
    """
    energy = building.predicted_energy_kwh_m2
    if energy is None:
        return 0.0, None
    score = normalize(energy, THRESHOLDS["energy_nzeb_kwh"], THRESHOLDS["energy_poor_kwh"])
    return score, None


def score_insulation_quality(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score insulation type with compound height and era overrides.
    Base formula: score = 1 − (U_wall / 2.5)
    Sources: ASBP 2025, Kang & Kim 2025, PNNL 2019

    Compound Rule 1 (Insulation × Height):
      none/low + height > 15m → 0.10 (fire-rated external cladding, specialist scaffolding)
      none/low + height ≤ 6m  → floor 0.25 (easy retrofit)
      high + any height        → 1.0 (fully done)

    Compound Rule 6 (Insulation × Era):
      none + 1945–1970 → 0.12 (solid concrete panel, no cavity wall, external only)
      none + 1970–2000 → 0.22 (cavity wall likely present, injection fill possible)
    """
    insulation = building.insulation_type
    if insulation is None:
        return 0.0, None
    height = building.building_height_m
    year   = building.year_built

    # Compound Rule 1: high insulation always scores 1.0 regardless of height
    if insulation == "high":
        return 1.0, None

    # Compound Rule 1: none/low on tall building — dominant constraint
    if insulation in ("none", "low") and height is not None and height > 15:
        return 0.10, None

    # Compound Rules 4 + 6: none insulation — collect all applicable constraints,
    # return the minimum (most conservative). Both can apply simultaneously.
    if insulation == "none":
        candidates = []

        # Rule 4: Building type constrains none-insulation score
        _type_none = {
            "industrial":    0.10,  # Large single-skin structures, external only, poor cost-benefit
            "institutional": 0.12,  # Large area, complex layout — harder than residential
            "commercial":    0.15,  # Larger surface area, more complex than residential
            "residential":   0.20,  # Well-understood process — bad but manageable
        }
        btype = building.building_type
        if btype in _type_none:
            candidates.append(_type_none[btype])

        # Rule 6: Construction era constrains cavity wall access
        if year is not None and 1945 <= year < 1970:
            candidates.append(0.12)  # Solid concrete panel, no cavity wall
        elif year is not None and 1970 <= year < 2000:
            candidates.append(0.22)  # Cavity wall likely present, injection fill possible

        if candidates:
            return min(candidates), None
        return INSULATION_SCORES.get("none", 0.20), None

    # Base score with floor
    score = INSULATION_SCORES.get(insulation, 0.0)
    floor = 0.10 if (height is not None and height > 15) else 0.25
    return max(score, floor), None


def score_construction_era(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score construction year via era → typical wall U-value.
    Formula: score = 1 − (U_typical / 2.5)
    Sources: EU Building Stock Observatory, Yun et al. 2024
    
    Key: 1945–1970 scores LOWEST (0.12) — post-war mass housing.
    """
    year = building.year_built
    if year is None:
        return 0.5, None
    
    if year < 1919:
        return ERA_SCORES["pre_1919"], None
    elif year < 1945:
        return ERA_SCORES["1919_1945"], None
    elif year < 1970:
        return ERA_SCORES["1945_1970"], None
    elif year < 1980:
        return ERA_SCORES["1970_1980"], None
    elif year < 2000:
        return ERA_SCORES["1980_2000"], None
    elif year < 2010:
        return ERA_SCORES["2000_2010"], None
    else:
        return ERA_SCORES["post_2010"], None


# ═══════════════════════════════════════════════════════════════
# CATEGORY 2: ORIENTATION & SOLAR EXPOSURE
# ═══════════════════════════════════════════════════════════════

def score_building_height(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score building height for retrofit complexity.
    Taller buildings require more scaffolding, fire-rated materials, and specialist contractors.
    Post-Grenfell: >18m triggers stricter cladding regulations in many jurisdictions.
    """
    h = building.building_height_m
    if h is None:
        return 0.5, None
    if h <= 6:
        return 1.0, None    # 1-2 storey: minimal scaffolding, no fire-rating constraints
    if h <= 15:
        return 0.75, None   # 3-5 storey: standard retrofit scope
    if h <= 30:
        return 0.50, None   # 5-10 storey: fire-rated insulation required
    return 0.25, None       # 10+ storey: post-Grenfell specialist compliance


def score_facade_orientation(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score facade orientation from solar irradiance ratios at ~41°N.
    Sources: PVGIS Barcelona data, Goia 2016

    Hard fail: N + cold + poor insulation/glazing (all four conditions must be true).
    Non-fatal warning if insulation and glazing are adequate despite N + cold.
    """
    orientation = building.facade_orientation
    if orientation is None:
        return 0.5, None
    score = ORIENTATION_SCORES.get(orientation, 0.5)

    if orientation == "N" and building.climate_zone == "cold":
        poor_insulation = building.insulation_type in ("none", "low") or building.insulation_type is None
        poor_glazing    = building.glazing_type in ("single", "single_tinted", "double_clear") or building.glazing_type is None
        if poor_insulation or poor_glazing:
            return score, "North-facing in cold climate limits passive solar fundamentally"
        # Good insulation AND good glazing — downgrade to warning only
        return 0.38, None

    return score, None




# ═══════════════════════════════════════════════════════════════
# CATEGORY 3: RENEWABLE ENERGY ACCESS
# ═══════════════════════════════════════════════════════════════

def score_roof_pv_potential(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """Score roof type for PV. Source: Cavadini & Cook 2021"""
    roof_type = building.roof_type
    if roof_type is None:
        return 0.5, None
    return ROOF_PV_SCORES.get(roof_type, 0.5), None


def score_existing_systems(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """Score non-PV green systems: rainwater harvesting + smart building systems.
    PV is handled separately by score_pv_compound() which factors in orientation and roof.

    0 systems → 0.20 (floor to 0.25), 1 system → 0.60, 2 systems → 1.00
    Floor: 0.25 — easily changeable parameter (systems can be installed).
    """
    has_rainwater = building.has_rainwater_harvesting
    has_smart     = building.has_smart_systems

    if has_rainwater is None and has_smart is None:
        return 0.5, None

    count = sum(1 for x in [has_rainwater, has_smart] if x)
    score = 0.20 + (count * 0.40)   # 0→0.20, 1→0.60, 2→1.00
    return max(0.25, min(1.0, score)), None


def score_pv_compound(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score PV installation potential using compound orientation × roof × installed logic.

    Compound Rule 3 (PV × Orientation × Roof):
      has_pv = True                           → 1.0  (fully done)
      has_pv = False + S/SE/SW + flat roof    → 0.55 (highest-return retrofit available)
      has_pv = False + N + pitched roof       → 0.20 (low return, not worth prioritising)
      has_pv = False + other                  → roof PV suitability × 0.40 (opportunity only)
    """
    has_pv      = building.has_pv_panels
    orientation = building.facade_orientation
    roof        = building.roof_type

    if has_pv:
        return 1.0, None

    if has_pv is False:
        if orientation in ("S", "SE", "SW") and roof == "flat":
            return 0.55, None  # Best PV opportunity — easy high-return retrofit
        if orientation == "N" and roof == "pitched":
            return 0.20, None  # Low yield, poor orientation + fixed angle

    # Fallback: roof suitability as proxy for opportunity (scaled — not yet installed)
    base = ROOF_PV_SCORES.get(roof, 0.5) if roof else 0.5
    return round(base * 0.40, 2), None


def score_hvac_type(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score HVAC type with compound insulation × climate × building type overrides.
    Base formula: score = 0.20 + 0.80 × (COP / 3.5) from HVAC_SCORES table.
    Source: Carroll, Chesser & Lyons 2020 (RSER 134, 110275)

    Compound Rule 7 (HVAC × Insulation × Climate):
      none + high + cold → 0.60 (heat-pump-ready, one step from optimal)
      none + none + cold → 0.05 (two interventions needed in cold climate)

    Compound Rule 3 (Building Type × HVAC):
      residential + none + high → 0.65 (single unit, easy heat pump installation)
      institutional + heat_pump + high → 0.90 (viable but complex zoning required)
      commercial/industrial/institutional + none/central → base − 0.15 (multi-zone penalty)
    """
    hvac       = building.hvac_type
    insulation = building.insulation_type
    climate    = building.climate_zone
    btype      = building.building_type

    if hvac is None:
        return 0.25, None  # Floor for easily-changeable parameter

    # Rule 3: residential + no HVAC + well insulated → easiest heat pump scenario
    if btype == "residential" and hvac == "none" and insulation == "high":
        return 0.65, None  # Single unit, well insulated, one step to optimal

    # Rule 3: institutional + heat pump + well insulated → viable but needs complex zoning
    if btype == "institutional" and hvac == "heat_pump" and insulation == "high":
        return 0.90, None  # Heat pump viable — institutional zoning adds complexity

    # Rule 7: none + insulation + cold climate compound (applies to non-residential or partial insulation)
    if hvac == "none":
        if insulation == "high" and climate == "cold":
            return 0.60, None  # Heat pump ready — insulation done, one step to optimal
        if insulation == "none" and climate == "cold":
            return 0.05, None  # Both insulation and HVAC needed; cold climate maximises risk

    base = HVAC_SCORES.get(hvac, 0.25)

    # Rule 3: non-residential buildings needing HVAC upgrade → multi-zone complexity penalty
    if btype in ("commercial", "industrial", "institutional") and hvac in ("none", "central"):
        base = max(0.0, base - 0.15)  # Multiple zones, larger equipment, complex controls

    return base, None


# ═══════════════════════════════════════════════════════════════
# CATEGORY 4: PASSIVE DESIGN POTENTIAL
# ═══════════════════════════════════════════════════════════════

def score_shading_orientation(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score shading × orientation compound rule.
    Captures how facade shading coverage interacts with solar orientation.
    Source: passive solar design fundamentals; Goia 2016.

    Rules:
      shading > 0.60 + S           → 0.20 (south solar advantage blocked)
      shading > 0.60 + SE/SW       → 0.30 (partial solar advantage blocked)
      shading ≤ 0.30 + S           → 1.00 (unobstructed south — maximum passive solar)
      shading ≤ 0.30 + SE/SW       → 0.85 (near-optimal south-adjacent unobstructed)
      shading > 0.60 + N           → 0.50 (shading a north face has little solar impact)
      all other combinations       → linear interpolation 0.70 – 0.40 on shading alone
      either value is None         → 0.50
    """
    shading     = building.shading_coverage
    orientation = building.facade_orientation

    if shading is None or orientation is None:
        return 0.5, None

    if shading > 0.60:
        if orientation == "S":
            return 0.20, None
        if orientation in ("SE", "SW"):
            return 0.30, None
        if orientation == "N":
            return 0.50, None

    if shading <= 0.30:
        if orientation == "S":
            return 1.00, None
        if orientation in ("SE", "SW"):
            return 0.85, None

    # All other combinations: linear 0.70 (no shading) → 0.40 (fully shaded)
    score = 0.70 - shading * 0.30
    return round(max(0.40, min(0.70, score)), 3), None


def score_passive_climate(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score climate × passive design compatibility.
    Captures whether the climate and orientation support passive solar strategies.

    Rules:
      mediterranean + (S, SE, SW) + shading ≤ 0.40 → 1.00 (fully viable)
      mediterranean + other conditions              → 0.70
      temperate     + (S, SE, SW)                   → 0.65
      temperate     + other orientations             → 0.50
      cold                                           → 0.30 (passive loses too much heat)
      climate is None                                → 0.50
    """
    climate     = building.climate_zone
    orientation = building.facade_orientation
    shading     = building.shading_coverage

    if climate is None:
        return 0.5, None

    if climate == "mediterranean":
        good_orient = orientation in ("S", "SE", "SW")
        low_shading = shading is not None and shading <= 0.40
        if good_orient and low_shading:
            return 1.00, None
        return 0.70, None

    if climate == "temperate":
        if orientation in ("S", "SE", "SW"):
            return 0.65, None
        return 0.50, None

    if climate == "cold":
        return 0.30, None

    return 0.50, None


# ═══════════════════════════════════════════════════════════════
# CATEGORY 5: CLIMATE-DESIGN ALIGNMENT
# ═══════════════════════════════════════════════════════════════

def score_material_climate(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score material-climate compatibility with compound era override for glass.
    Literature-normalized: Balaras 2017, Al Mafraq 2020, ORNL, Salehpour 2023
    Uncertainty: ±0.10–0.15

    Compound Rule 4 (Facade Material × Construction Era):
      glass + year < 1985 → 0.20 (structural curtain wall, cannot replace without reconstruction)
      glass + year > 2000 → 0.35 (modular panels, expensive but replaceable)
    """
    material = building.facade_material
    climate  = building.climate_zone
    year     = building.year_built

    if material is None or climate is None:
        return 0.5, None

    # Compound Rule 4: glass era overrides climate-material table
    if material == "glass":
        if year is not None and year < 1985:
            return 0.20, None  # Structural curtain wall — cannot replace without reconstruction
        if year is not None and year > 2000:
            return 0.35, None  # Modular unitised panels — expensive but possible

    return MATERIAL_CLIMATE_SCORES.get((material, climate), 0.5), None


def score_building_type(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score building type (policy/program accessibility) with compound era penalty.

    Compound Rule 1 (Building Type × Construction Era):
      residential + year > 2000  → 1.0  (modern residential, easiest retrofit candidate)
      commercial/industrial + year < 1970 → −0.15 (deep-plan concrete, complex logistics)
      institutional + year < 1970         → −0.12 (complex systems, public funding routes available)
      residential + year < 1970           → −0.05 (individual units, manageable)
    """
    btype = building.building_type
    if btype is None:
        return 0.5, None

    year = building.year_built

    # Rule 1: residential post-2000 → fully rewarded (modern, easiest retrofit)
    if btype == "residential" and year is not None and year > 2000:
        return 1.0, None

    base = BUILDING_TYPE_SCORES.get(btype, 0.5)

    # Rule 1: pre-1970 era penalty by building type
    if year is not None and year < 1970:
        if btype in ("commercial", "industrial"):
            base -= 0.15  # Deep-plan concrete structures, complex retrofit logistics
        elif btype == "institutional":
            base -= 0.12  # Schools/hospitals — complex but publicly funded routes available
        elif btype == "residential":
            base -= 0.05  # Individual units can be tackled separately, more manageable

    return max(0.0, base), None


def score_vegetation(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score presence of vegetation on or around the building facade.
    Vegetation reduces urban heat island effect and improves microclimate.
    True → 0.80, False → 0.40.
    """
    has_veg = building.has_vegetation
    if has_veg is None:
        return 0.5, None
    return 0.80 if has_veg else 0.40, None


# ═══════════════════════════════════════════════════════════════
# CATEGORY 6: REGULATION & EPC BASELINE
# ═══════════════════════════════════════════════════════════════

def score_carbon_emissions(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Score carbon emissions. Formula: score = (80 − C) / 60
    Scope: operational carbon. Sources: DGNB 2021, Annex 72
    """
    carbon = building.predicted_carbon_kgco2_m2
    if carbon is None:
        return 0.0, None
    score = normalize(carbon, THRESHOLDS["carbon_target"], THRESHOLDS["carbon_poor"])
    return score, None


def score_epc_potential(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """Score EPC rating potential (same formula as energy consumption)."""
    energy = building.predicted_energy_kwh_m2
    if energy is None:
        return 0.5, None
    score = normalize(energy, THRESHOLDS["energy_nzeb_kwh"], THRESHOLDS["energy_poor_kwh"])
    return score, None


# ═══════════════════════════════════════════════════════════════
# INTERACTION PENALTIES
# ═══════════════════════════════════════════════════════════════
# Buildings are systems — components interact. These penalties
# capture emergent effects that additive scoring misses.
# Each penalty is derived from specific research findings.
# ═══════════════════════════════════════════════════════════════

def penalty_glazing_wwr(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Penalty when poor glazing meets high WWR.
    
    Physical basis: Q_window = U × WWR × A_facade × ΔT
    The product U×WWR determines heat loss per unit facade area.
    
    Source: Goia 2016 — WWR and glazing cannot be evaluated independently.
    Max penalty: 0.25 (on 0–1 category scale, i.e., up to 25 points from category)
    """
    glazing = building.glazing_type
    wwr = building.window_wall_ratio
    
    if glazing is None or wwr is None:
        return 0.0, None
    
    u_value = GLAZING_U_VALUES.get(glazing, 2.8)
    
    if u_value <= 1.0:
        return 0.0, None
    
    excess_u = (u_value - 1.0) / (GLAZING_U_REF - 1.0)
    excess_wwr = max(0, (wwr - 0.30)) / 0.40
    
    penalty = excess_u * excess_wwr * 0.25
    penalty = min(penalty, 0.25)
    
    if penalty > 0.05:
        msg = (
            f"Glazing-WWR interaction: U={u_value} × WWR={wwr:.2f} "
            f"causes {penalty:.0%} envelope penalty"
        )
        return penalty, msg
    
    return penalty, None


def penalty_hvac_insulation(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Penalty when heat pump is installed in poorly insulated building.
    
    Source: Carroll, Chesser & Lyons 2020 (RSER 134, 110275):
    "Heat pumps are only efficient in well insulated buildings."
    
    UK field trials: COP drops from 2.8 to 1.2-1.4 in poorly insulated homes.
    This means the HVAC score of 0.84 (for heat_pump) is overstated when
    insulation is poor — the heat pump won't deliver its rated performance.
    
    Penalty applies only when heat_pump is paired with none/low insulation.
    Max penalty: 0.20
    """
    hvac = building.hvac_type
    insulation = building.insulation_type
    
    if hvac is None or insulation is None:
        return 0.0, None
    
    if hvac != "heat_pump":
        return 0.0, None
    
    insulation_u = INSULATION_U_VALUES.get(insulation, 1.0)
    
    # No penalty if wall U ≤ 0.8 (medium or better insulation)
    if insulation_u <= 0.8:
        return 0.0, None
    
    # Penalty scales with how far insulation is from acceptable
    # U=0.8 → 0 penalty; U=2.0 → max penalty
    excess = (insulation_u - 0.8) / (2.0 - 0.8)
    penalty = min(excess * 0.20, 0.20)
    
    if penalty > 0.0:
        msg = (
            f"Heat pump in poorly insulated building (wall U≈{insulation_u}) — "
            f"real COP will be well below rated 2.8 (Carroll et al. 2020)"
        )
        return penalty, msg
    
    return 0.0, None


def penalty_era_insulation(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Penalty when claimed insulation quality is implausible for building age.
    
    Source: Yun et al. 2024 — insulation degrades ~8.7% after 10-15 years,
    >10.2% after 20 years. A 1960 building with "medium" insulation
    (U≈0.50) is physically implausible without documented retrofit.
    
    This penalty doesn't change the score dramatically but flags uncertainty.
    Max penalty: 0.10
    """
    year = building.year_built
    insulation = building.insulation_type
    
    if year is None or insulation is None:
        return 0.0, None
    
    insulation_u = INSULATION_U_VALUES.get(insulation, 1.0)
    
    # What U-value would we expect for this era (without retrofit)?
    if year < 1919:
        expected_u = 2.0
    elif year < 1945:
        expected_u = 1.8
    elif year < 1970:
        expected_u = 2.2
    elif year < 1980:
        expected_u = 1.3
    elif year < 2000:
        expected_u = 0.8
    elif year < 2010:
        expected_u = 0.45
    else:
        expected_u = 0.25
    
    # If claimed insulation is significantly better than era would suggest,
    # the data is suspect — apply a small credibility penalty
    gap = expected_u - insulation_u
    
    # Only penalize if claimed U is more than 0.5 better than era default
    if gap > 0.5:
        severity = min((gap - 0.5) / 1.5, 1.0)  # Normalize 0-1
        penalty = severity * 0.10
        msg = (
            f"Building from {year} claims insulation U≈{insulation_u} "
            f"but era typical is U≈{expected_u} — has building been retrofitted?"
        )
        return penalty, msg
    
    return 0.0, None


def penalty_type_height(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Additional penalty when occupied building type meets tall building height.

    Compound Rule 2 (Building Type × Building Height):
      residential + height > 15m   → 0.10 (occupied units, disruption very hard to manage)
      institutional + height > 15m → 0.08 (cannot be fully vacated, phased works required)
      commercial + height > 15m    → 0.00 (can potentially be vacated floor by floor — standard penalty only)
      industrial + height > 15m    → 0.00 (typically unoccupied during works)

    Applied to Category 1 (Envelope & Energy) on top of existing height insulation penalties.
    """
    btype  = building.building_type
    height = building.building_height_m

    if btype is None or height is None or height <= 15:
        return 0.0, None

    if btype == "residential":
        return 0.10, (
            f"Residential building at {height:.0f}m — occupied units make disruption very hard to manage"
        )
    if btype == "institutional":
        return 0.08, (
            f"Institutional building at {height:.0f}m — cannot be fully vacated; phased works required"
        )
    return 0.0, None  # Commercial/industrial: no additional penalty beyond standard height constraint


def penalty_glass_cold_climate(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Penalty when glass facade meets cold climate.

    Compound Rule 9: glass + cold → 0.15 penalty to climate-design category.
    A glass curtain wall in a cold climate is a near-rebuild-level problem:
    the heat loss cannot be mitigated through standard retrofit interventions alone.
    Source: Building physics fundamentals; MATERIAL_CLIMATE_SCORES glass/cold = 0.30 (lowest)
    """
    if building.facade_material == "glass" and building.climate_zone == "cold":
        return 0.15, (
            "Glass facade in cold climate — extreme heat loss, "
            "near-rebuild-level problem, cannot be fully mitigated by retrofit"
        )
    return 0.0, None


def penalty_orientation_climate(building: BuildingInputs) -> Tuple[float, Optional[str]]:
    """
    Adjustment when orientation and climate interact unfavorably.
    
    Source: Goia 2016 — south-facing in Mediterranean has LOWEST optimal WWR
    (overheating risk), while in cold climates south is optimal.
    Chi et al. 2020 — SW-NW facades in warm climates have NO viable WWR.
    
    This adjusts the orientation score based on climate context.
    Max penalty: 0.10
    """
    orientation = building.facade_orientation
    climate = building.climate_zone
    
    if orientation is None or climate is None:
        return 0.0, None
    
    # West/Southwest in Mediterranean — overheating risk (Chi et al. 2020)
    if climate == "mediterranean" and orientation in ("W", "SW", "NW"):
        return 0.08, f"{orientation}-facing in Mediterranean climate — afternoon overheating risk"
    
    # South in hot Mediterranean — not as beneficial as in cold (Goia 2016)
    if climate == "mediterranean" and orientation == "S":
        return 0.05, "South-facing in Mediterranean — overheating risk may outweigh heating benefit"
    
    # North in cold — already flagged as hard fail in orientation score
    # No additional penalty needed
    
    return 0.0, None
