import math
import requests
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor


def geocode_address(address: str):
    resp = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": address, "format": "json", "limit": 1},
        headers={"User-Agent": "RetroGrade-App/1.0"},
        timeout=10,
    )
    resp.raise_for_status()
    results = resp.json()
    if not results:
        raise ValueError(f"Could not geocode: {address}")
    return float(results[0]["lat"]), float(results[0]["lon"])


def get_climate_data(lat: float, lon: float, orientation: str) -> dict:
    """
    Fetch climate data using two parallel API calls:
      - Hourly (2022): accurate solar radiation, wind speed, temperature
      - Daily (2020-2022): 3-year averaged monthly data for robust Köppen classification
    Using a single year for Köppen can give wrong results in anomalously dry years
    (e.g. Barcelona 2023 was classified BSk instead of Csa due to record low rainfall).
    """
    def _fetch(params):
        r = requests.get(
            "https://archive-api.open-meteo.com/v1/archive",
            params=params, timeout=30,
        )
        r.raise_for_status()
        return r.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        f_hourly = pool.submit(_fetch, {
            "latitude": lat, "longitude": lon,
            "start_date": "2022-01-01", "end_date": "2022-12-31",
            "hourly":  "temperature_2m,shortwave_radiation,wind_speed_10m",
            "timezone": "auto",
        })
        f_daily = pool.submit(_fetch, {
            "latitude": lat, "longitude": lon,
            "start_date": "2020-01-01", "end_date": "2022-12-31",
            "daily":   "temperature_2m_max,temperature_2m_min,precipitation_sum",
            "timezone": "auto",
        })
        d_hourly = f_hourly.result()
        d_daily  = f_daily.result()

    h     = d_hourly.get("hourly", {})
    daily = d_daily.get("daily",  {})

    # ── Hourly arrays (2022) ───────────────────────────────────────────────────
    temp_h  = [t for t in h.get("temperature_2m",      []) if t is not None]
    solar_h = [s for s in h.get("shortwave_radiation", []) if s is not None]
    wind_h  = [w for w in h.get("wind_speed_10m",      []) if w is not None]

    # ── Daily arrays (2020-2022, 3 years) ─────────────────────────────────────
    times   = daily.get("time", [])
    d_max   = daily.get("temperature_2m_max",  [])
    d_min   = daily.get("temperature_2m_min",  [])
    d_prec  = daily.get("precipitation_sum",   [])

    # ── Temperature stats (2022 hourly) ───────────────────────────────────────
    temp_min  = min(temp_h,  default=-5.0)
    temp_max_ = max(temp_h,  default=35.0)

    # HDD / CDD from 2022 daily means only (current-year building performance)
    means_2022 = [
        (mx + mn) / 2
        for t, mx, mn in zip(times, d_max, d_min)
        if t and t.startswith("2022") and mx is not None and mn is not None
    ]
    hdd = sum(max(0, 18 - m) for m in means_2022)
    cdd = sum(max(0, m - 18) for m in means_2022)

    # ── Solar & wind (2022 hourly) ─────────────────────────────────────────────
    max_solar = max(solar_h, default=500.0)
    avg_solar = sum(solar_h) / len(solar_h) if solar_h else 150.0
    wind_avg  = sum(wind_h) / len(wind_h) * 3.6 if wind_h else 10.0  # m/s → km/h

    # Orientation-adjusted solar index — includes diagonal orientations
    _orient_deg = {
        "south-facing": 180, "north-facing": 0,
        "east-facing":   90, "west-facing":  270,
        "se-facing":    135, "sw-facing":    225,
        "ne-facing":     45, "nw-facing":    315,
    }
    orient_deg  = _orient_deg.get(orientation.lower(), 180)
    solar_index = avg_solar * math.cos(math.radians(orient_deg - 180))

    # Daylight index = average daily hours with meaningful solar radiation
    daylight_index = (
        sum(1 for s in solar_h if s > 10) / len(solar_h) * 24
        if solar_h else 12.0
    )

    # ── Köppen from 3-year monthly averages ───────────────────────────────────
    # Group daily values by calendar month (handles leap years automatically)
    mo_max  = defaultdict(list)
    mo_min  = defaultdict(list)
    mo_prec = defaultdict(list)
    for t, mx, mn, pr in zip(times, d_max, d_min, d_prec):
        if not t:
            continue
        m = int(t[5:7])  # "2020-01-15" → 1
        if mx is not None: mo_max[m].append(mx)
        if mn is not None: mo_min[m].append(mn)
        if pr is not None: mo_prec[m].append(pr)

    # Monthly means / sums averaged over 3 years
    m_max  = [sum(mo_max[m])  / len(mo_max[m])  if mo_max[m]  else 0.0 for m in range(1, 13)]
    m_min  = [sum(mo_min[m])  / len(mo_min[m])  if mo_min[m]  else 0.0 for m in range(1, 13)]
    m_prec = [sum(mo_prec[m]) / 3                                        for m in range(1, 13)]

    koppen_class, koppen_label = _koppen(m_max, m_min, m_prec, lat)

    radar_values = [
        min(1.0, hdd       / 3000),
        min(1.0, cdd       / 1500),
        min(1.0, daylight_index / 15),
        min(1.0, wind_avg  / 30),
        min(1.0, max_solar / 1000),
    ]

    return {
        "temp_min":       round(temp_min,  1),
        "temp_max":       round(temp_max_, 1),
        "hdd":            round(hdd,  1),
        "cdd":            round(cdd,  1),
        "max_solar":      round(max_solar, 1),
        "daylight_index": round(daylight_index, 2),
        "wind_index":     round(wind_avg,  2),
        "solar_index":    round(solar_index, 2),
        "koppen_class":   koppen_class,
        "koppen_label":   koppen_label,
        "radar_values":   [round(v, 2) for v in radar_values],
    }


def _koppen(m_max, m_min, m_prec, lat):
    """Simplified Köppen-Geiger classification from monthly averages."""
    means     = [(mx + mn) / 2 for mx, mn in zip(m_max, m_min)]
    t_ann     = sum(means) / 12
    p_ann     = sum(m_prec)
    t_min_mo  = min(means)
    t_max_mo  = max(means)
    n_above10 = sum(1 for t in means if t > 10)

    # Group A: Tropical
    if t_min_mo >= 18:
        return ("Af", "Tropical Rainforest") if min(m_prec) >= 60 else ("Am", "Tropical Monsoon")

    # Group B: Arid
    summer_prec = sum(m_prec[3:9])
    if   summer_prec > p_ann * 0.7: p_thresh = t_ann * 20 + 280
    elif summer_prec < p_ann * 0.3: p_thresh = t_ann * 20
    else:                            p_thresh = t_ann * 20 + 140
    if p_ann < p_thresh / 2:
        return ("BWh", "Hot Desert")  if t_ann >= 18 else ("BWk", "Cold Desert")
    if p_ann < p_thresh:
        return ("BSh", "Hot Steppe")  if t_ann >= 18 else ("BSk", "Cold Steppe")

    # Group C: Temperate
    if 0 < t_min_mo < 18:
        winter_prec = m_prec[10:] + m_prec[:3]
        dry_summer  = (min(m_prec[5:8]) < 40 and
                       max(m_prec[5:8]) < max(winter_prec) / 3)
        if dry_summer:
            return ("Csa", "Hot-summer Mediterranean") if t_max_mo >= 22 else ("Csb", "Warm Mediterranean")
        if t_max_mo >= 22:  return ("Cfa", "Humid Subtropical")
        if n_above10 >= 4:  return ("Cfb", "Oceanic")
        return ("Cfc", "Subpolar Oceanic")

    # Group D: Continental
    if t_min_mo <= 0:
        if t_max_mo >= 22:  return ("Dfa", "Hot-summer Humid Continental")
        if n_above10 >= 4:  return ("Dfb", "Warm-summer Humid Continental")
        return ("Dfc", "Subarctic")

    return ("Cfb", "Oceanic")
