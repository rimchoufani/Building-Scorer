# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**RetroGrade** — a multi-step ML webapp that evaluates the green retrofit potential of existing buildings.
A user fills in a questionnaire (building metadata + facade photo); the pipeline runs image segmentation,
geocoding, climate data fetching, energy regression, feasibility scoring, and outputs a PDF report.

## Build Status

| Step | Status | What it does |
|------|--------|-------------|
| Step 01 — Image Segmentation | Built | SegFormer+CLIP → WWR, material, vegetation %, shading % + overlay image |
| Step 01b — Geocoding | Built | Nominatim → lat/lon |
| Step 01c — Climate | Built | Open-Meteo (parallel: hourly 2022 + daily 2020-2022) → Koppen class, HDD/CDD, solar/wind |
| Step 02 — Regression | Built | RandomForest → energy kWh/m²/yr + carbon kgCO₂e/m² |
| Step 03 — Feasibility Score | Built | Rule-based engine → 0-100 score, 5-category breakdown, compound rules, recommendations |
| Step 04 — PDF Report | Built | ReportLab → 7-section PDF |

All steps run sequentially in a single `POST /api/submit` call. All CSV updates are batched into one write at the end.

## Directory Structure

```
Green_Design_ML/
├── backend/
│   ├── main.py              # FastAPI app — full pipeline Steps 00-04
│   ├── climate.py           # Geocoding + climate data (parallel API calls)
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── vite.config.js
│   ├── package.json
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── index.css
│       └── pages/
│           ├── Landing.jsx / Landing.css
│           ├── Questionnaire.jsx    # 4-step form: building info, systems, green features, image+weights
│           └── Success.jsx          # score display, category bars, PDF download
├── Step-01-image-processing/
│   └── integrated_analyzer.py   # SegFormer x2 + CLIP — imported by backend/main.py
├── Step-02-regression-model/
│   ├── src/train_regression.py  # Run once to generate the model
│   ├── models/                  # git-ignored — regenerate with train_regression.py
│   └── data/green_architecture_dataset (1).csv   # training data only — NOT used for scoring
├── Step-03-feasibility-score-calculator/
│   └── scorer/
│       ├── __init__.py
│       ├── engine.py      # calculate_viability_score(BuildingInputs) -> dict
│       ├── inputs.py      # BuildingInputs dataclass
│       ├── criteria.py    # Individual scoring functions + compound rules + interaction penalties
│       ├── confidence.py  # Data completeness + contradiction detection
│       └── weights.py     # Scoring constants and lookup tables
├── Step-04-report-generation/
│   └── retrograde_report_1.py   # generate_report(data_dict, output_path)
├── uploads/       # Saved facade images + _overlay images (git-ignored, created at runtime)
├── reports/       # Generated PDFs (git-ignored, created at runtime)
├── RetroGrade-Data.csv          # Shared data store — one row per submission
└── .gitignore
```

## How to Run

### Backend (FastAPI)
```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

**Heavy dependencies** (not in requirements.txt — install once):
```bash
pip install torch transformers open_clip_torch opencv-python
```

### Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Vite proxies `/api/*` -> `http://localhost:8000`. Both must run simultaneously.

### Train regression model (once only)
```bash
cd Step-02-regression-model
python src/train_regression.py
# Saves to: models/step1_energy_carbon_regressor.joblib
```

## Key Architecture Decisions

### Pipeline data flow
`POST /api/submit` runs all steps, collects all CSV column updates into `csv_updates: dict`,
then writes once at the end via `_update_csv()`.

**RetroGrade-Data.csv columns (exact order):**
Session ID, Building Facade Image, Building Function, Location, Latitude, Longitude,
Orientation, Year built, Glazing Type, Building Height (m), Insulation Type, HVAC Type,
Roof Type, Presence of Solar Panels, Presence of Smart Systems,
Presence of Rainwater Harvesting Systems, Presence of Vegetation,
Climate Zone, Facade Material, Window-to-wall Ratio, Shading Coverage,
Predicted energy consumption, Predicted Carbon Emission, Weights, Feasibility Score

The CSV write logic handles schema upgrades gracefully — if new columns are added,
existing rows get empty values rather than overwriting the file.

### User inputs (questionnaire — 4 steps)
- Step 0: building_function, location, year_built, building_height_m (optional)
- Step 1: orientation, glazing_type, insulation_type, hvac_type, roof_type (all required)
- Step 2: solar_panels, smart_systems, rainwater_harvesting (toggles)
- Step 3: facade image upload + optional weight sliders (5 weights, default [30, 20, 20, 15, 15])

### Data source rules (CRITICAL)
Every scored parameter must come only from direct user inputs, image segmentation output,
or regression model output. The green_architecture_dataset.csv is training data only and
must NOT be used to infer, proxy, or fill any scored parameter.
- `window_wall_ratio` is image-derived (`wwr_percent / 100`)
- `facade_material` is image-derived (`detected_materials[0]["material"]`)
- `has_vegetation` is image-derived (`veg_cover_percent > 5`) — NOT a user input
- `shading_coverage` is image-derived (`shading_coverage_percent / 100`) — NOT a user input
- `predicted_energy_kwh_m2` and `predicted_carbon_kgco2_m2` come from the regression model output as-is — no unit conversion applied

### Custom weights
User submits 5 weight sliders. After `calculate_viability_score()` runs, `main.py` re-applies
the user's normalized `w_list` to `category_breakdown` to compute the final displayed score.
Category keys (in order): envelope_energy, orientation_solar, renewable_access,
passive_design, climate_design

### Glazing types (passed directly to scorer, no mapping needed)
"single" | "single_tinted" | "double_clear" | "double_low_e" | "triple_clear" | "triple_low_e"

### Roof types (passed directly to scorer, no mapping needed)
"flat" | "pitched" | "green"

### Form value mappings (main.py)
- Insulation: "Eco"->"high", "Standard"->"low", "None"->"none"
- HVAC: "Conventional"->"central", "Renewable"->"heat_pump"
- Orientation: "North-facing"->"N", "South-facing"->"S", etc.
- Roof: "flat"|"pitched"|"green" passed through directly

### Score colour thresholds (interface + report)
- score > 90: blue (#2563a8) — "Retrofitting Not Required"
- score >= 50: green (#00c896) — "Retrofit Recommended"
- score < 50: red (#e05555) — "Rebuilding Recommended"

### Verdict strings
- hard_fails present → "REBUILDING RECOMMENDED — STRUCTURAL LIMITATIONS"
- score >= 75 → "HIGH VIABILITY"
- score >= 50 → "MEDIUM VIABILITY"
- score < 50  → "LOW VIABILITY"
- Custom weight override in main.py: >90 → "RETROFITTING NOT REQUIRED", >=50 → "RETROFIT RECOMMENDED", <50 → "REBUILDING RECOMMENDED"

---

## Feasibility Scorer — Full Specification

### Category weights (final_score = weighted sum)
| Category | Key | Weight |
|----------|-----|--------|
| Envelope & Energy | envelope_energy | 30% |
| Orientation & Solar | orientation_solar | 20% |
| Renewable Access | renewable_access | 20% |
| Passive Design | passive_design | 15% |
| Climate-Design | climate_design | 15% |

### Category 1: Envelope & Energy (sub-weights)
WWR 0.20 + Glazing 0.20 + Energy 0.25 + Insulation 0.15 + Era 0.10 + Height 0.10
Minus: envelope_penalty (glazing_wwr + hvac_insulation + era_insulation + type_height penalties)

**WWR ideal ranges and hard fail limits are building-type-aware:**
- Residential (default): ideal 0.20–0.40, hard fail per glazing type (base table)
- Commercial: ideal 0.30–0.55, hard fail limits +0.10 vs residential
- Institutional: ideal 0.20–0.45, hard fail limits +0.05 vs residential
- Industrial: ideal 0.05–0.15, hard fail fixed at 0.35 for any glazing type

### Category 2: Orientation & Solar
orientation_score × 1.0, minus p_orient_clim penalty

### Category 3: Renewable Access (sub-weights)
PV compound 0.40 + non-PV systems 0.35 + HVAC 0.25

### Category 4: Passive Design (sub-weights)
shading_orientation 0.60 + passive_climate 0.40
- `score_shading_orientation`: compound of shading_coverage × facade_orientation
  - shading > 0.60 + S → 0.20; shading > 0.60 + SE/SW → 0.30; shading > 0.60 + N → 0.50
  - shading ≤ 0.30 + S → 1.0; shading ≤ 0.30 + SE/SW → 0.85
  - all other → linear 0.70–0.40 on shading_coverage alone
- `score_passive_climate`: compound of climate_zone × orientation × shading_coverage
  - mediterranean + S/SE/SW + shading ≤ 0.40 → 1.0; mediterranean other → 0.70
  - temperate + S/SE/SW → 0.65; temperate other → 0.50; cold → 0.30
- shading_coverage is image-derived (0–1); None → 0.5 default for both functions

### Category 5: Climate-Design (sub-weights)
material 0.35 + building_type 0.20 + vegetation 0.15 + carbon 0.30
Minus: p_glass_cold penalty (Rule 9)
Plus: green_roof_bonus +0.10 (Rule 10), clamped [0, 100]

### Score floors and ceilings (easily-vs-hard-to-change)
- Easily changeable (glazing, insulation, HVAC, PV, smart, rainwater): floor 0.25
- Hard-to-change (glazing on pre-1919, insulation on >15m): floor 0.10
- Best-in-class values score 1.0: triple_low_e, insulation=high, heat_pump, post_2010,
  residential, brick/mediterranean, timber/temperate, timber/cold

### Compound scoring rules (criteria.py)
All compound rules override individual scores when specific parameter combinations are detected:

**Rule 1 — Insulation × Height:**
- insulation high + any height → 1.0
- insulation none/low + height > 15m → 0.10 (fire-rated cladding, specialist scaffolding)
- insulation none/low + height ≤ 6m → floor 0.25 (easy retrofit)

**Rule 2 — Glazing × Era (floor logic):**
- single/single_tinted + year < 1919 → floor 0.10 (heritage windows, planning restrictions)
- single/single_tinted + year > 1980 → floor 0.25 (easy aluminium frame swap)

**Rule 3 — PV × Orientation × Roof (score_pv_compound):**
- has_pv = True → 1.0
- has_pv = False + S/SE/SW + flat roof → 0.55 (highest-return retrofit)
- has_pv = False + N + pitched roof → 0.20 (low return)
- has_pv = False + other → roof_pv_score × 0.40 (opportunity only)

**Rule 4 — Facade Material × Era:**
- glass + year < 1985 → 0.20 (structural curtain wall, cannot replace without reconstruction)
- glass + year > 2000 → 0.35 (modular panels, expensive but possible)

**Rule 5 — WWR × Height (hard fail in engine):**
- WWR > 0.50 + height > 20m → hard fail, total score capped at 30 (curtain wall system)

**Rule 6 — Insulation × Era:**
- insulation none + year 1945–1970 → 0.12 (solid concrete panel, no cavity wall)
- insulation none + year 1970–2000 → 0.22 (cavity wall likely, injection fill possible)

**Rule 7 — HVAC × Insulation × Climate (score_hvac_type):**
- hvac none + insulation high + climate cold → 0.60 (heat-pump-ready)
- hvac none + insulation none + climate cold → 0.05 (two interventions needed)
- residential + none + high insulation → 0.65 (single unit, easiest heat pump scenario)
- institutional + heat_pump + high insulation → 0.90 (viable, complex zoning)
- commercial/industrial/institutional + none/central → base − 0.15 (multi-zone penalty)

**Rule 8 — Shading × Orientation:** Implemented as `score_shading_orientation()` in Category 4.

**Rule 9 — Glass + Cold Penalty (penalty_glass_cold_climate):**
- glass facade + cold climate → −0.15 to climate-design category

**Rule 10 — Green Roof Bonus:**
- roof_type = green → +0.10 to climate-design category

**Rule 11 — Insulation × None × Building Type:**
- industrial + none → 0.10; institutional + none → 0.12; commercial + none → 0.15; residential + none → 0.20
Combined with Rule 6 via min() — most conservative value wins.

**Rule 12 — Building Type × Era:**
- residential + year > 2000 → 1.0
- commercial/industrial + year < 1970 → base − 0.15
- institutional + year < 1970 → base − 0.12
- residential + year < 1970 → base − 0.05

### North-facing hard-fail (criteria.py)
Compound condition — ALL four must be true to trigger hard fail:
- facade_orientation == "N"
- climate_zone == "cold"
- insulation_type in ("none", "low") OR None
- glazing_type in ("single", "single_tinted", "double_clear") OR None
If N+cold but good insulation AND good glazing → non-fatal warning, orientation score 0.38.

### Interaction penalties (additive, applied at category level)
- `glazing_wwr`: poor glazing × high WWR → envelope penalty (max 0.25) — Goia 2016
- `hvac_insulation`: heat_pump × none/low insulation → envelope penalty (max 0.20) — Carroll 2020
- `era_insulation`: claimed insulation implausible for building age → envelope credibility penalty (max 0.10) — Yun 2024
- `orientation_climate`: W/SW/NW or S in Mediterranean → orientation penalty (max 0.10) — Goia 2016, Chi 2020
- `type_height`: residential > 15m → −0.10; institutional > 15m → −0.08 — affects envelope category
- `glass_cold_climate`: glass + cold → climate-design penalty −0.15 — Rule 9

---

## Image Segmentation Output (Step 01)

`integrated_analyzer.analyze(pil_img)` returns `img_results`:
- `img_results["metrics"]["wwr_percent"]` → `window_wall_ratio = wwr / 100` in scorer
- `img_results["metrics"]["veg_cover_percent"]` → `has_vegetation = veg_pct > 5` for scoring; `vegetation_pct` shown in report
- `img_results["metrics"]["shading_coverage_percent"]` → `shading_coverage = value / 100` for scoring in Category 4
- `img_results["metrics"]["detected_materials"][0]["material"]` → `facade_material` in scorer
- `img_results["visuals"]["overlay"]` (PIL Image) → saved as `uploads/{session_id}_overlay.jpg`

None of the above are user inputs — all come from the image model.

## Climate Data (climate.py)

Two parallel API calls via ThreadPoolExecutor:
- Hourly 2022: temperature, solar radiation, wind speed (for HDD/CDD, solar index, radar)
- Daily 2020-2022: 3-year monthly averages for robust Koppen classification

`_koppen_to_zone()` maps Koppen code → scorer climate_zone:
- Cs*, BWh, BSh, Af, Am → "mediterranean"
- D*, ET, EF, BWk, BSk → "cold"
- Everything else (Cfb, Cfa, etc.) → "temperate"

## Report Generator (retrograde_report_1.py)

`generate_report(data: dict, output_path: str)`
Section order: Cover → About → 01 Score → 02 Profile → 03 Images → 04 Climate → 05 Energy → 06 Solutions → 07 Impact

Key `data` dict fields used by report:
- Building profile: building_function, year_built, orientation, glazing_type, building_height_m,
  insulation_type, hvac_type, roof_type, solar_panels, smart_systems, rainwater_harvesting
- Image segmentation: wwr, vegetation_pct, shading_pct, facade_image_path, overlay_image_path, pixel_breakdown, material_breakdown
- Climate: koppen_class, koppen_label, temp_min, temp_max, hdd, cdd, max_solar, daylight_index, wind_index, radar_values, solar_index
- Scoring: total_score, scenario, category_scores (list of {label, weight, score, max, note})
- Solutions: list of {title, description, priority, score_uplift, energy_saving}
- Impact: energy_before/after, carbon_before/after, epc_before/after, projected savings

## Design Tokens (frontend)
- Colors: --bg #0d0d0d, --green #00c896, --orange #f47a49, --surface #1a1a1a
- Font: Roboto (Google Fonts)
- API: frontend calls /api/*, proxied by Vite to localhost:8000

## Known Limitations
- Image analysis models (~1.5 GB) load on first startup (~60s); if not installed, Step 01 is skipped gracefully and all image-derived fields (wwr, facade_material, has_vegetation, shading_coverage) default to 0/None
- Regression model must be trained once before Step 02 works (train_regression.py)
- glazing_type and roof_type are user-supplied inputs — not detected from image
- Climate uses 2020-2022 historical data; 2023+ anomalies will not affect Koppen classification
- green_architecture_dataset.csv is used ONLY for regression model training — never for scoring
