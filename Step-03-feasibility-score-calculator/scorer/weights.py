# scorer/weights.py
# ═══════════════════════════════════════════════════════════════
# SCORING METHODOLOGY
# ═══════════════════════════════════════════════════════════════
# All scores are derived using one of two methods:
#
# GROUP 1 — Formula-based:  score = 1 − (metric / reference_worst)
#   Applies to: glazing, insulation, HVAC, energy, carbon, WWR, era
#   Every number traces to a measurable physical property + cited source.
#
# GROUP 2 — Literature-normalized:
#   Applies to: facade material × climate, orientation, roof PV, building type
#   Scores derived from relative energy performance differences in
#   peer-reviewed studies, normalized to 0–1.
#
# See scoring_methodology.md for full derivation of every value.
# ═══════════════════════════════════════════════════════════════


# ═══════════════════════════════════════════════════════════════
# REFERENCE VALUES FOR FORMULAS
# ═══════════════════════════════════════════════════════════════

# Worst-case glazing U-value: single-pane aluminium frame
# Source: ASHRAE Fundamentals Ch.15
GLAZING_U_REF = 5.8  # W/m²K

# Worst-case wall U-value: uninsulated hollow concrete block
# Source: PNNL-28690 (2019) literature review
WALL_U_REF = 2.5  # W/m²K

# Best real-world ASHP COP from field trials
# Source: Carroll et al. 2020 — Canadian trial achieved 3.0–3.5
HVAC_COP_BEST = 3.5

# HVAC base offset: having ANY system makes retrofit easier
# (existing hydronic distribution, electrical infrastructure)
# Source: Carroll et al. 2020 — "high capital costs of retrofitting
# existing wet water heating systems" is a primary barrier
HVAC_BASE_OFFSET = 0.20


# ═══════════════════════════════════════════════════════════════
# CATEGORY WEIGHTS (must sum to 1.0)
# ═══════════════════════════════════════════════════════════════

CATEGORY_WEIGHTS = {
    "envelope_energy":      0.30,
    "orientation_solar":    0.20,
    "renewable_access":     0.20,
    "passive_design":       0.15,
    "climate_design":       0.15,
}


# ═══════════════════════════════════════════════════════════════
# THRESHOLDS
# ═══════════════════════════════════════════════════════════════

THRESHOLDS = {
    # Energy — Source: EPBD NZEB definition; Diakaki et al. 2007
    "energy_nzeb_kwh":   50,    # Nearly Zero-Energy Building target
    "energy_poor_kwh":   200,   # EU average poor performance

    # Carbon — Source: DGNB 2021; IEA EBC Annex 72
    # Scope: operational carbon (energy use × grid factor)
    "carbon_target":     20,    # kgCO₂/m²·yr — realistic retrofit target
    "carbon_poor":       80,    # kgCO₂/m²·yr — upper EU range

    # Window-wall ratio — Source: Goia 2016 (Solar Energy 132)
    # Midpoint of Mediterranean and temperate optima
    "wwr_hard_fail":     0.70,  # Default; overridden by glazing-aware limits
    "wwr_ideal_min":     0.20,
    "wwr_ideal_max":     0.40,
}


# ═══════════════════════════════════════════════════════════════
# GLAZING — Formula-based: score = 1 − (U / 5.8)
# Source: ASHRAE Fundamentals, EN 673, Goia 2016
# ═══════════════════════════════════════════════════════════════

GLAZING_U_VALUES = {
    "single":         5.5,   # EN 673: single clear 4mm
    "single_tinted":  5.3,   # EN 673: single tinted/absorbing
    "double_clear":   2.8,   # EN 673: double clear, 12mm air gap
    "double_low_e":   1.5,   # EN 673: double low-E, argon fill
    "triple_clear":   1.6,   # EN 673: triple clear, 2×12mm air
    "triple_low_e":   0.7,   # Goia 2016 baseline; EN 673 triple low-E argon
}

GLAZING_SCORES = {
    "single":         0.05,  # 1 − (5.5/5.8) = 0.052
    "single_tinted":  0.09,  # 1 − (5.3/5.8) = 0.086
    "double_clear":   0.52,  # 1 − (2.8/5.8) = 0.517
    "double_low_e":   0.74,  # 1 − (1.5/5.8) = 0.741
    "triple_clear":   0.72,  # 1 − (1.6/5.8) = 0.724
    "triple_low_e":   1.00,  # Best available glazing — fully done
}

GLAZING_SCORE_DEFAULT = 0.52  # Assume double_clear (most common stock)


# ═══════════════════════════════════════════════════════════════
# INSULATION — Formula-based: score = 1 − (U_wall / 2.5)
# Sources: ASBP 2025, Kang & Kim 2025, PNNL 2019
# ═══════════════════════════════════════════════════════════════

INSULATION_U_VALUES = {
    "none":   2.0,   # Uninsulated solid brick/stone (ASBP 2025: 1.5–2.0)
    "low":    1.0,   # 40mm retrofit insulation (ASBP 2025: achieves ~0.70)
    "medium": 0.50,  # 60mm insulation "sweet spot" (ASBP 2025)
    "high":   0.20,  # 120mm+ or VIP (Kang & Kim 2025: 0.240 target)
}

INSULATION_SCORES = {
    "none":   0.20,  # 1 − (2.0/2.5) = 0.200
    "low":    0.60,  # 1 − (1.0/2.5) = 0.600
    "medium": 0.80,  # 1 − (0.50/2.5) = 0.800
    "high":   1.00,  # Best available insulation — fully done
}


# ═══════════════════════════════════════════════════════════════
# HVAC — Formula-based: score = 0.20 + 0.80 × (COP / 3.5)
# Source: Carroll, Chesser & Lyons 2020 (RSER 134, 110275)
# ═══════════════════════════════════════════════════════════════

HVAC_COP_VALUES = {
    "heat_pump": 2.8,   # Mid-range retrofit ASHP (Carroll 2020 field trials)
    "central":   0.90,  # Condensing gas boiler AFUE (Kelly & Cockroft 2011)
    "split":     1.0,   # Cooling-only split A/C: effective annual COP ~1.0
    "none":      0.0,   # No mechanical system
}

HVAC_SCORES = {
    "heat_pump": 1.00,  # Best available HVAC — fully done
    "central":   0.41,  # 0.20 + 0.80 × (0.9/3.5) = 0.406
    "split":     0.43,  # 0.20 + 0.80 × (1.0/3.5) = 0.429
    "none":      0.25,  # No system — floor for easily changeable parameter
}


# ═══════════════════════════════════════════════════════════════
# CONSTRUCTION ERA — Formula-based via era → U-value mapping
# score = 1 − (typical_wall_U / 2.5)
# Source: EU Building Stock Observatory, Yun et al. 2024
# ═══════════════════════════════════════════════════════════════

ERA_U_VALUES = {
    "pre_1919":   2.0,
    "1919_1945":  1.8,
    "1945_1970":  2.2,   # Post-war mass construction — WORST era
    "1970_1980":  1.3,
    "1980_2000":  0.8,
    "2000_2010":  0.45,
    "post_2010":  0.25,
}

ERA_SCORES = {
    "pre_1919":   0.20,  # 1 − (2.0/2.5)
    "1919_1945":  0.28,  # 1 − (1.8/2.5)
    "1945_1970":  0.12,  # 1 − (2.2/2.5) — post-war mass housing worst
    "1970_1980":  0.48,  # 1 − (1.3/2.5)
    "1980_2000":  0.68,  # 1 − (0.8/2.5)
    "2000_2010":  0.82,  # 1 − (0.45/2.5)
    "post_2010":  1.00,  # Best construction era — fully done
}


# ═══════════════════════════════════════════════════════════════
# ORIENTATION — Literature-normalized
# Based on annual solar irradiance on vertical surfaces at ~41°N
# Source: PVGIS data for Barcelona; Goia 2016
# ═══════════════════════════════════════════════════════════════

ORIENTATION_SCORES = {
    "S":  1.00,   # ~1050 kWh/m²·yr — maximum solar access
    "SE": 0.90,   # ~950 kWh/m²·yr
    "SW": 0.90,   # ~950 kWh/m²·yr
    "E":  0.71,   # ~750 kWh/m²·yr
    "W":  0.71,   # ~750 kWh/m²·yr
    "NE": 0.52,   # ~550 kWh/m²·yr
    "NW": 0.52,   # ~550 kWh/m²·yr
    "N":  0.38,   # ~400 kWh/m²·yr
}


# ═══════════════════════════════════════════════════════════════
# ROOF PV SUITABILITY — Literature-normalized
# Source: Cavadini & Cook 2021 (Applied Energy 296)
# ═══════════════════════════════════════════════════════════════

ROOF_PV_SCORES = {
    "flat":    1.00,  # Optimal tilt/azimuth possible
    "green":   0.85,  # +1.8% PV yield (Cavadini 2021) but added complexity
    "pitched": 0.80,  # Orientation-dependent; avg ~0.85 for random azimuth
}


# ═══════════════════════════════════════════════════════════════
# FACADE MATERIAL × CLIMATE — Literature-normalized
# Sources: Balaras 2017, Al Mafraq 2020, ORNL, Salehpour 2023
# Uncertainty: ±0.10–0.15
# ═══════════════════════════════════════════════════════════════

MATERIAL_CLIMATE_SCORES = {
    # Mediterranean (Barcelona-like)
    ("brick",    "mediterranean"): 1.00,  # Best material for climate — fully rewarded
    ("concrete", "mediterranean"): 0.75,
    ("timber",   "mediterranean"): 0.60,
    ("steel",    "mediterranean"): 0.45,
    ("glass",    "mediterranean"): 0.35,

    # Temperate (Central Europe)
    ("timber",   "temperate"): 1.00,  # Best material for climate — fully rewarded
    ("brick",    "temperate"):  0.80,
    ("concrete", "temperate"):  0.75,
    ("steel",    "temperate"):  0.55,
    ("glass",    "temperate"):  0.45,

    # Cold (Northern Europe)
    ("timber",   "cold"): 1.00,  # Best material for climate — fully rewarded
    ("brick",    "cold"):  0.70,
    ("concrete", "cold"):  0.55,
    ("steel",    "cold"):  0.40,
    ("glass",    "cold"):  0.30,
}


# ═══════════════════════════════════════════════════════════════
# BUILDING TYPE — Policy/program-based (judgment)
# ═══════════════════════════════════════════════════════════════

BUILDING_TYPE_SCORES = {
    "residential":   1.00,  # Best policy/program accessibility — fully rewarded
    "commercial":    0.70,
    "institutional": 0.65,  # Schools/hospitals — complex systems, public funding often available
    "industrial":    0.45,
}
