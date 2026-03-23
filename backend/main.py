"""
RetroGrade Backend — Full Pipeline (Steps 00–04)
=================================================
POST /api/submit  runs all steps in sequence:
  00  Save user inputs + facade image → RetroGrade-Data.csv
  01  Image segmentation (SegFormer + CLIP) → WWR, material, veg, shading
  01b Geocoding (Nominatim) → lat/lon
  01c Climate data (Open-Meteo) → climate zone
  02  Regression model → energy + carbon
  03  Feasibility scoring (custom engine) → viability score + recommendations
  04  PDF report generation → reports/<session_id>.pdf

All CSV column updates are batched into a single read-write at the end,
so the file is never written more than once per submission.

GET /api/report/<session_id>  serves the generated PDF.

Run with:
    cd backend
    uvicorn main:app --port 8000
"""

import sys, io, json, os
from datetime import datetime, date
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from climate import geocode_address, get_climate_data

# ── Paths ──────────────────────────────────────────────────────────────────────
BASE       = Path(__file__).parent.parent
CSV_PATH   = BASE / "RetroGrade-Data.csv"
IMG_DIR    = BASE / "uploads"
REPORT_DIR = BASE / "reports"
IMG_DIR.mkdir(exist_ok=True)
REPORT_DIR.mkdir(exist_ok=True)

# ── Step 01: Image analysis (SegFormer × 2 + CLIP) ────────────────────────────
sys.path.insert(0, str(BASE / "Step-01-image-processing"))
image_analyzer = None
try:
    from integrated_analyzer import IntegratedFacadeAnalyzer
    print("[INFO] Loading image analysis models (SegFormer + CLIP) — ~60 s on first run...")
    image_analyzer = IntegratedFacadeAnalyzer()
    print("[OK]  Image analysis models ready.")
except Exception as e:
    print(f"[WARN] Image analysis not available: {e}")

# ── Step 02: Regression model ──────────────────────────────────────────────────
reg_model = None
try:
    import joblib
    _model_path = BASE / "Step-02-regression-model" / "models" / "step1_energy_carbon_regressor.joblib"
    if _model_path.exists():
        reg_model = joblib.load(str(_model_path))
        print("[OK]  Regression model loaded.")
    else:
        print(f"[WARN] Regression model not found — run train_regression.py to create it.")
except Exception as e:
    print(f"[WARN] Could not load regression model: {e}")

# ── Step 03: Feasibility scorer ────────────────────────────────────────────────
sys.path.insert(0, str(BASE / "Step-03-feasibility-score-calculator"))
scorer_available = False
try:
    from scorer.inputs import BuildingInputs
    from scorer.engine import calculate_viability_score
    scorer_available = True
    print("[OK]  Feasibility scorer loaded.")
except Exception as e:
    print(f"[WARN] Feasibility scorer not available: {e}")

# ── Step 04: Report generator ──────────────────────────────────────────────────
sys.path.insert(0, str(BASE / "Step-04-report-generation"))
report_available = False
try:
    from retrograde_report_1 import generate_report
    report_available = True
    print("[OK]  Report generator loaded.")
except Exception as e:
    print(f"[WARN] Report generator not available: {e}")

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(title="RetroGrade API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exact column order — must match RetroGrade-Data.csv header
CSV_COLUMNS = [
    "Session ID", "Building Facade Image", "Building Function",
    "Location", "Latitude", "Longitude", "Orientation", "Year built",
    "Glazing Type", "Building Height (m)",
    "Insulation Type", "HVAC Type", "Roof Type",
    "Presence of Solar Panels", "Presence of Smart Systems",
    "Presence of Rainwater Harvesting Systems", "Presence of Vegetation",
    "Climate Zone", "Facade Material", "Window-to-wall Ratio", "Shading Coverage",
    "Predicted energy consumption", "Predicted Carbon Emission",
    "Weights", "Feasibility Score",
]

# ── Mapping helpers ────────────────────────────────────────────────────────────

# Form orientation label → scorer compass code
ORIENT_MAP = {
    "south-facing": "S", "north-facing": "N",
    "east-facing":  "E", "west-facing":  "W",
    "se-facing":   "SE", "sw-facing":   "SW",
    "ne-facing":   "NE", "nw-facing":   "NW",
    # Plain compass words as fallback
    "south": "S", "north": "N", "east": "E", "west": "W",
}

# Form insulation label → scorer key
INS_MAP = {
    "none": "none", "low": "low", "medium": "medium",
    "high": "high", "standard": "low", "eco": "high",
}

# Form HVAC label → scorer key
HVAC_MAP = {
    "conventional": "central",
    "heat pump":    "heat_pump",
    "split ac":     "split",
    "none":         "none",
    "renewable":    "heat_pump",
}

# Category metadata for the report (key, display label, weight string, max points)
CAT_META = [
    ("envelope_energy",    "Envelope & Thermal Performance", "30%", 100),
    ("orientation_solar",  "Orientation & Solar Exposure",   "20%", 100),
    ("renewable_access",   "Renewable Energy Access",        "20%", 100),
    ("passive_design",     "Passive Design Potential",        "15%", 100),
    ("climate_design",     "Climate-Design Alignment",       "15%", 100),
]


def _koppen_to_zone(code: str) -> str:
    """Convert Köppen code to the three-level scorer climate zone."""
    if code.startswith(("Cs", "BWh", "BSh", "Af", "Am")):
        return "mediterranean"
    if code.startswith(("D", "ET", "EF", "BWk", "BSk")):
        return "cold"
    return "temperate"  # Cfb, Cfa, Cfc and everything else


def _energy_to_epc(kwh: float) -> str:
    """Map predicted energy intensity (kWh/m²/yr) to an EPC letter."""
    if kwh < 50:  return "A"
    if kwh < 95:  return "B"
    if kwh < 150: return "C"
    if kwh < 230: return "D"
    if kwh < 330: return "E"
    if kwh < 450: return "F"
    return "G"


def _update_csv(session_id: str, updates: dict):
    """
    Read the CSV once, update the row for session_id, write it back once.
    Called a single time at the end of the pipeline with all column updates
    batched together — avoids multiple read-write cycles.
    """
    if not CSV_PATH.exists():
        return
    try:
        df = pd.read_csv(CSV_PATH, dtype=str)
    except Exception:
        return
    if "Session ID" not in df.columns:
        return
    mask = df["Session ID"] == session_id
    for col, val in updates.items():
        if col in df.columns:
            df.loc[mask, col] = str(val) if val is not None else ""
    df.to_csv(CSV_PATH, index=False)


# ── Main submit endpoint ───────────────────────────────────────────────────────
@app.post("/api/submit")
async def submit(
    image:   UploadFile = File(...),   # facade photo
    form:    str        = Form(...),   # JSON string — building metadata
    weights: str        = Form(None),  # optional JSON list of 6 weight numbers
):
    """
    Runs the full 5-step pipeline for one building submission.
    Returns JSON with per-step status so the frontend can show results.
    All CSV updates happen in a single write at the very end.
    """
    try:
        data   = json.loads(form)
        w_list = json.loads(weights) if weights else [30, 20, 20, 15, 15]

        # ── STEP 00: Save user inputs ─────────────────────────────────────────
        session_id = datetime.now().strftime("%Y%m%d-%H%M%S")

        # Save uploaded image
        ext      = Path(image.filename).suffix.lower() or ".jpg"
        img_path = IMG_DIR / f"{session_id}{ext}"
        img_bytes = await image.read()
        img_path.write_bytes(img_bytes)

        # Write the initial row to the CSV (pipeline columns blank for now)
        row = {col: "" for col in CSV_COLUMNS}
        row["Session ID"]                               = session_id
        row["Building Facade Image"]                    = str(img_path)
        row["Building Function"]                        = data.get("building_function", "")
        row["Location"]                                 = data.get("location", "")
        row["Orientation"]                              = data.get("orientation", "")
        row["Year built"]                               = data.get("year_built", "")
        row["Glazing Type"]                             = data.get("glazing_type", "")
        row["Building Height (m)"]                      = data.get("building_height_m", "")
        row["Insulation Type"]                          = data.get("insulation_type", "")
        row["HVAC Type"]                                = data.get("hvac_type", "")
        row["Roof Type"]                                = data.get("roof_type", "")
        row["Presence of Solar Panels"]                 = "Yes" if data.get("solar_panels")           else "No"
        row["Presence of Smart Systems"]                = "Yes" if data.get("smart_systems")          else "No"
        row["Presence of Rainwater Harvesting Systems"] = "Yes" if data.get("rainwater_harvesting")   else "No"
        row["Presence of Vegetation"]                   = ""  # filled after image segmentation
        row["Weights"]                                  = json.dumps(w_list)

        df_new = pd.DataFrame([row], columns=CSV_COLUMNS)
        if CSV_PATH.exists():
            try:
                existing = pd.read_csv(CSV_PATH, dtype=str)
                # Add any missing columns (schema upgrade) rather than overwriting
                for col in CSV_COLUMNS:
                    if col not in existing.columns:
                        existing[col] = ""
                # Reorder to match current schema
                existing = existing.reindex(columns=CSV_COLUMNS, fill_value="")
                combined = pd.concat([existing, df_new], ignore_index=True)
                combined.to_csv(CSV_PATH, index=False)
            except Exception:
                df_new.to_csv(CSV_PATH, index=False)
        else:
            df_new.to_csv(CSV_PATH, index=False)

        results     = {"session_id": session_id, "steps": {}}
        csv_updates = {}  # Collect all column updates; written once at the end

        # Values passed between steps
        wwr                 = 0.0
        veg_pct             = 0.0
        shading_pct         = 0.0
        shading_coverage    = 0.0   # 0–1, derived from image segmentation
        has_vegetation      = False  # derived from image segmentation (veg_pct > 5%)
        facade_material     = ""
        seg_metrics     = {}   # full metrics dict from image analyzer
        overlay_path    = None
        lat = lon       = None
        climate         = {}
        energy          = None
        carbon          = None
        score_result    = {}

        # ── STEP 01: Image segmentation ───────────────────────────────────────
        if image_analyzer:
            try:
                from PIL import Image as PILImage
                pil_img     = PILImage.open(io.BytesIO(img_bytes)).convert("RGB")
                img_results = image_analyzer.analyze(pil_img)
                m           = img_results["metrics"]

                wwr             = round(m["wwr_percent"],              2)
                veg_pct         = round(m["veg_cover_percent"],         2)
                shading_pct     = round(m.get("shading_coverage_percent", 0), 2)
                shading_coverage = round(shading_pct / 100.0, 4)
                facade_material = m["detected_materials"][0]["material"]
                seg_metrics     = m

                # Save segmentation overlay image for PDF report
                try:
                    _overlay = img_results.get("visuals", {}).get("overlay")
                    if _overlay:
                        overlay_path = IMG_DIR / f"{session_id}_overlay{ext}"
                        _overlay.save(str(overlay_path))
                except Exception:
                    pass

                has_vegetation = veg_pct > 5
                csv_updates.update({
                    "Window-to-wall Ratio":   wwr,
                    "Shading Coverage":       shading_pct,
                    "Facade Material":        facade_material,
                    "Presence of Vegetation": "Yes" if has_vegetation else "No",
                })

                results["steps"]["image_segmentation"] = {
                    "status":          "ok",
                    "wwr_percent":     wwr,
                    "vegetation_pct":  veg_pct,
                    "facade_material": facade_material,
                    "materials":       m["detected_materials"][:3],
                    "pixel_counts":    m.get("pixel_counts", {}),
                }
            except Exception as e:
                results["steps"]["image_segmentation"] = {"status": "error", "detail": str(e)}
        else:
            results["steps"]["image_segmentation"] = {
                "status": "skipped",
                "detail": "Image analysis models not loaded — install torch, transformers, open_clip_torch, opencv-python",
            }

        # ── STEP 01b: Geocoding ────────────────────────────────────────────────
        try:
            lat, lon = geocode_address(data.get("location", ""))
            csv_updates.update({"Latitude": lat, "Longitude": lon})
            results["steps"]["geocoding"] = {"status": "ok", "lat": lat, "lon": lon}
        except Exception as e:
            results["steps"]["geocoding"] = {"status": "error", "detail": str(e)}

        # ── STEP 01c: Climate data ─────────────────────────────────────────────
        if lat is not None:
            try:
                climate = get_climate_data(lat, lon, data.get("orientation", "South-facing"))
                csv_updates["Climate Zone"] = climate.get("koppen_class", "")
                results["steps"]["climate"] = {"status": "ok", **climate}
            except Exception as e:
                results["steps"]["climate"] = {"status": "error", "detail": str(e)}
        else:
            results["steps"]["climate"] = {
                "status": "skipped",
                "detail": "Geocoding failed — cannot fetch climate data",
            }

        # ── STEP 02: Energy & carbon regression ───────────────────────────────
        if reg_model:
            try:
                _rt = data.get("roof_type", "flat").lower()
                _roof_label = {"green": "Green", "flat": "Standard", "pitched": "Standard"}.get(_rt, "Standard")
                X = pd.DataFrame([{
                    "vegetation_presence":  int(has_vegetation),
                    "solar_panel_presence": int(bool(data.get("solar_panels"))),
                    "facade_material":      facade_material if facade_material else "Brick",
                    "roof_type":            _roof_label,
                    "window_wall_ratio":    round(wwr / 100, 4),
                    "solar_installation":   int(bool(data.get("solar_panels"))),
                    "green_roof":           int(_rt == "green"),
                    "year_built":           int(data.get("year_built", 1980)),
                    "insulation_type":      data.get("insulation_type", "Standard"),
                    "hvac_type":            data.get("hvac_type", "Conventional"),
                    "building_function":    data.get("building_function", "Residential"),
                    "rainwater_harvesting": int(bool(data.get("rainwater_harvesting"))),
                    "smart_systems":        int(bool(data.get("smart_systems"))),
                }])

                energy, carbon = reg_model.predict(X)[0]
                energy = round(float(energy), 2)
                carbon = round(float(carbon), 2)

                csv_updates.update({
                    "Predicted energy consumption": energy,
                    "Predicted Carbon Emission":    carbon,
                })
                results["steps"]["regression"] = {
                    "status": "ok", "energy_kwh": energy, "carbon_kg": carbon,
                }
            except Exception as e:
                results["steps"]["regression"] = {"status": "error", "detail": str(e)}
        else:
            results["steps"]["regression"] = {
                "status": "skipped",
                "detail": "Regression model not loaded — run train_regression.py to create it",
            }

        # ── STEP 03: Feasibility scoring ───────────────────────────────────────
        if scorer_available:
            try:
                orient_key   = ORIENT_MAP.get(data.get("orientation", "").lower(), "S")
                ins_key      = INS_MAP.get(data.get("insulation_type", "").lower(), "low")
                hvac_key     = HVAC_MAP.get(data.get("hvac_type", "").lower(), "central")
                btype_key    = data.get("building_function", "Residential").lower()
                climate_zone = _koppen_to_zone(climate.get("koppen_class", "Cfb"))

                # glazing_type options:
                #   "single"        — Single pane (worst, U=5.5 W/m2K)
                #   "single_tinted" — Single tinted/absorbing pane (U=5.3 W/m2K)
                #   "double_clear"  — Double clear glass, 12mm air gap (U=2.8 W/m2K)
                #   "double_low_e"  — Double low-E with argon fill (U=1.5 W/m2K)
                #   "triple_clear"  — Triple clear glass (U=1.6 W/m2K)
                #   "triple_low_e"  — Triple low-E with argon fill (best, U=0.7 W/m2K)
                glazing_key = data.get("glazing_type") or None

                # building_height_m: total building height in metres (float)
                _ht = data.get("building_height_m")
                height_m = float(_ht) if _ht else None

                # roof_type: "flat" | "pitched" | "green" (direct from user input)
                _roof = data.get("roof_type", "flat").lower()
                roof_key = _roof if _roof in ("flat", "pitched", "green") else "flat"

                building = BuildingInputs(
                    window_wall_ratio        = round(wwr / 100, 4) if wwr else None,
                    facade_material          = facade_material.lower() if facade_material else None,
                    shading_coverage         = shading_coverage if shading_coverage > 0 else None,
                    building_type            = btype_key,
                    year_built               = int(data.get("year_built", 1980)),
                    facade_orientation       = orient_key,
                    climate_zone             = climate_zone,
                    # glazing_type: pass directly from user input (no mapping needed)
                    glazing_type             = glazing_key,
                    hvac_type                = hvac_key,
                    roof_type                = roof_key,
                    insulation_type          = ins_key,
                    building_height_m        = height_m,
                    has_pv_panels            = bool(data.get("solar_panels")),
                    has_rainwater_harvesting = bool(data.get("rainwater_harvesting")),
                    has_smart_systems        = bool(data.get("smart_systems")),
                    has_vegetation           = has_vegetation,
                    predicted_energy_kwh_m2  = energy,
                    predicted_carbon_kgco2_m2= carbon,
                )

                score_result = calculate_viability_score(building)

                # Apply user's custom weights to recompute the final score
                _cat_keys = [k for k, *_ in CAT_META]
                _w_total  = sum(w_list) or 100
                _w_norm   = [w / _w_total for w in w_list]
                _bd       = score_result["category_breakdown"]
                _custom_score = round(
                    sum(_bd.get(k, 0) * w for k, w in zip(_cat_keys, _w_norm)), 1)
                _custom_verdict = (
                    "RETROFITTING NOT REQUIRED" if _custom_score > 90 else
                    "RETROFIT RECOMMENDED"      if _custom_score >= 50 else
                    "REBUILDING RECOMMENDED"
                )
                score_result = {**score_result, "score": _custom_score, "verdict": _custom_verdict}
                csv_updates["Feasibility Score"] = _custom_score

                results["steps"]["feasibility"] = {
                    "status":             "ok",
                    "score":              score_result["score"],
                    "verdict":            score_result["verdict"],
                    "category_breakdown": score_result["category_breakdown"],
                    "recommendations":    score_result["recommendations"],
                    "hard_fails":         score_result["hard_fails"],
                    "weights":            w_list,
                }
            except Exception as e:
                results["steps"]["feasibility"] = {"status": "error", "detail": str(e)}
        else:
            results["steps"]["feasibility"] = {
                "status": "skipped",
                "detail": "Feasibility scorer not loaded",
            }

        # ── STEP 04: PDF report ────────────────────────────────────────────────
        if report_available and score_result:
            try:
                epc = _energy_to_epc(energy) if energy is not None else "?"

                # Pixel breakdown table for the report
                pc       = seg_metrics.get("pixel_counts", {})
                total_px = max(1, pc.get("wall", 0) + pc.get("window", 0))
                pixel_breakdown = [
                    ["Wall (grey)",      f'{pc.get("wall",       0) / total_px * 100:.1f}%'],
                    ["Windows (blue)",   f'{pc.get("window",     0) / total_px * 100:.1f}%'],
                    ["Vegetation",       f'{pc.get("vegetation", 0) / total_px * 100:.1f}%'],
                    ["Shading Coverage", f'{shading_pct:.1f}%'],
                ]

                # Material confidence table for the report
                raw_mats = seg_metrics.get("detected_materials") or [{"material": facade_material or "Unknown", "confidence": 0.0}]
                mat_breakdown = [
                    [m["material"], f'{m["confidence"]:.2f}',
                     "HIGH CONFIDENCE" if i == 0 else ("SECONDARY" if i == 1 else "TRACE")]
                    for i, m in enumerate(raw_mats[:3])
                ]

                # Category scores table for the report — use actual user weights
                breakdown = score_result.get("category_breakdown", {})
                _w_total_pct = sum(w_list) or 100
                category_scores = [
                    {"label": label,
                     "weight": f"{round(w_list[i] / _w_total_pct * 100)}%",
                     "score": round(breakdown.get(key, 0), 1), "max": max_val, "note": ""}
                    for i, (key, label, _, max_val) in enumerate(CAT_META)
                ]

                # Convert recommendation strings to solution objects for the report
                solutions = []
                for i, rec in enumerate(score_result.get("recommendations", [])[:5]):
                    is_priority = rec.startswith("PRIORITY:")
                    priority    = "HIGH" if (is_priority or i == 0) else ("MED" if i < 3 else "LOW")
                    parts       = rec.replace("PRIORITY: ", "").split(" — ", 1)
                    title       = parts[0].strip()[:60]
                    desc        = parts[1].strip() if len(parts) > 1 else rec
                    solutions.append({
                        "title":        title,
                        "description":  desc,
                        "priority":     priority,
                        "score_uplift": "",
                        "energy_saving": "",
                    })

                # ── Post-retrofit impact estimates ────────────────────────────────
                # Assumes a "comprehensive retrofit" (insulation + glazing + HVAC + PV).
                # Reduction potential: ~40% for LOW viability, ~50% for MED, ~60% for HIGH.
                # These are indicative estimates; a full Stage-2 energy audit refines them.
                fscore = score_result["score"]
                reduction = 0.40 if fscore < 50 else (0.50 if fscore < 75 else 0.60)
                e_before  = round(energy or 0, 1)
                e_after   = round(max(35.0, e_before * (1 - reduction)), 1)
                c_before  = round(carbon or 0, 1)
                c_after   = round(max(10.0, c_before * (1 - reduction)), 1)

                report_data = {
                    "report_id":            f"RG-{session_id}",
                    "report_date":          date.today().strftime("%d %B %Y"),
                    "location_label":       data.get("location", ""),
                    "facade_image_path":    str(img_path),
                    "overlay_image_path":   str(overlay_path) if overlay_path else None,
                    "building_function":    data.get("building_function", ""),
                    "latitude":             lat or 0.0,
                    "longitude":            lon or 0.0,
                    "year_built":           int(data.get("year_built", 1980)),
                    "orientation":          data.get("orientation", ""),
                    "glazing_type":         data.get("glazing_type", ""),
                    "building_height_m":    height_m,
                    "insulation_type":      data.get("insulation_type", ""),
                    "hvac_type":            data.get("hvac_type", ""),
                    "roof_type":            data.get("roof_type", "flat"),
                    "solar_panels":         bool(data.get("solar_panels")),
                    "smart_systems":        bool(data.get("smart_systems")),
                    "rainwater_harvesting": bool(data.get("rainwater_harvesting")),
                    "has_vegetation":       has_vegetation,
                    "wwr":                  wwr,
                    "vegetation_pct":       veg_pct,
                    "shading_pct":          shading_pct,
                    "facade_material":      facade_material or "Unknown",
                    "material_confidence":  raw_mats[0]["confidence"] if raw_mats else 0.0,
                    "pixel_breakdown":      pixel_breakdown,
                    "material_breakdown":   mat_breakdown,
                    "temp_min":             climate.get("temp_min",       0),
                    "temp_max":             climate.get("temp_max",      30),
                    "hdd":                  climate.get("hdd",            0),
                    "cdd":                  climate.get("cdd",            0),
                    "max_solar":            climate.get("max_solar",      0),
                    "daylight_index":       climate.get("daylight_index", 0),
                    "wind_index":           climate.get("wind_index",     0),
                    "koppen_class":         climate.get("koppen_class",  ""),
                    "koppen_label":         climate.get("koppen_label",  ""),
                    "solar_index":          climate.get("solar_index",    0),
                    "radar_values":         climate.get("radar_values",  [0, 0, 0, 0, 0]),
                    "energy_kwh":           e_before,
                    "carbon_kg":            c_before,
                    "epc_rating":           epc,
                    # Impact simulation fields (Section 07 of the PDF)
                    "energy_before":           e_before,
                    "energy_after":            e_after,
                    "carbon_before":           c_before,
                    "carbon_after":            c_after,
                    "epc_before":              epc,
                    "epc_after":               _energy_to_epc(e_after),
                    "projected_energy_saving": f"-{e_before - e_after:.0f} kWh/m2/yr",
                    "projected_carbon_saving": f"-{c_before - c_after:.0f} kgCO2e/m2",
                    "projected_epc":           _energy_to_epc(e_after),
                    "total_score":          score_result["score"],
                    "scenario":             score_result["verdict"],
                    "category_scores":      category_scores,
                    "solutions":            solutions,
                }

                pdf_path = REPORT_DIR / f"{session_id}.pdf"
                generate_report(report_data, str(pdf_path))

                results["steps"]["report"] = {
                    "status":       "ok",
                    "pdf_filename": f"{session_id}.pdf",
                }
            except Exception as e:
                results["steps"]["report"] = {"status": "error", "detail": str(e)}
        else:
            results["steps"]["report"] = {
                "status": "skipped",
                "detail": "Report not generated — scorer unavailable or scoring failed",
            }

        # ── Single CSV write: update all pipeline columns at once ──────────────
        if csv_updates:
            _update_csv(session_id, csv_updates)

        return results

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── PDF download ───────────────────────────────────────────────────────────────
@app.get("/api/report/{session_id}")
def download_report(session_id: str):
    """Serve the generated PDF for a given session."""
    pdf_path = REPORT_DIR / f"{session_id}.pdf"
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Report not found for this session")
    return FileResponse(
        str(pdf_path),
        media_type="application/pdf",
        filename=f"RetroGrade_{session_id}.pdf",
    )


# ── Health check ───────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {
        "status":             "RetroGrade API running",
        "image_analysis":     "ready" if image_analyzer   else "not loaded",
        "regression_model":   "ready" if reg_model        else "not loaded",
        "feasibility_scorer": "ready" if scorer_available else "not loaded",
        "report_generator":   "ready" if report_available else "not loaded",
    }
