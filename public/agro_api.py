
import os, re, json, math, time, asyncio
from datetime import datetime, date
from typing import Optional

import joblib
import numpy as np
import httpx
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware


# Weather: Now using Open-Meteo (free, no API key needed)
BASE = os.path.dirname(os.path.abspath(__file__))

# Season → month mapping
MONTH_TO_SEASON = {
    1:"rabi",2:"rabi",3:"zaid",4:"zaid",5:"zaid",
    6:"kharif",7:"kharif",8:"kharif",9:"kharif",10:"kharif",
    11:"rabi",12:"rabi"
}
SEASON_DISPLAY = {
    "kharif": "Kharif — Monsoon (June–October)",
    "rabi":   "Rabi — Winter (November–March)",
    "zaid":   "Zaid — Summer (March–May)",
}
SEASON_SOW_ADVICE = {
    "kharif": "Best time to sow is June or July with onset of monsoon.",
    "rabi":   "Best time to sow is October or November after monsoon.",
    "zaid":   "Best time to sow is March or April in summer.",
}
MONTH_NAMES = {
    1:"January",2:"February",3:"March",4:"April",5:"May",6:"June",
    7:"July",8:"August",9:"September",10:"October",11:"November",12:"December"
}

# ══════════════════════════════════════════════════════════════
#  LOAD MODELS
# ══════════════════════════════════════════════════════════════

def L(f):
    p = os.path.join(BASE, f)
    return joblib.load(p) if os.path.exists(p) else None

mrf           = L("mrf.pkl")
ovr           = L("ovr.pkl")
le_soil       = L("le_soil.pkl")
le_season     = L("le_season.pkl")
le_water      = L("le_water.pkl")
le_crop       = L("le_crop.pkl")
crop_defaults = L("crop_defaults.pkl")
soil_defaults = L("soil_defaults.pkl")
global_def    = L("global_def.pkl")
crop_list_ovr = L("crop_list_ovr.pkl")
crop_info     = L("crop_info.pkl")

print("✅ Models loaded" if ovr else "⚠️  Models missing — run train_all.py first")

# ══════════════════════════════════════════════════════════════
#  SOIL NORMALIZER
# ══════════════════════════════════════════════════════════════

SOIL_MAP = {
    r"alluvial":  "alluvial",
    r"black cotton|heavy black|medium black|shallow black|\bcotton\b": "black",
    r"clay loamy|clay loam": "clay loamy",
    r"red loamy|red lateritic|rich red loamy": "red loamy",
    r"sandy loamy|sandy clay loamy|sandy loam": "sandy loamy",
    r"laterite": "laterite",
    r"^clay": "clay",
    r"^red\b": "red",
    r"^sandy\b": "sandy",
    r"loamy|loam|well.drained|friable": "loamy",
}
def norm_soil(s):
    s = str(s).lower().strip()
    for p, r in SOIL_MAP.items():
        if re.search(p, s): return r
    return s

# ══════════════════════════════════════════════════════════════
#  CACHES
# ══════════════════════════════════════════════════════════════

_cache = {}
def cache_get(key):
    if key in _cache:
        ts, val = _cache[key]
        # Weather cache: 10 min. Soil/GW cache: 30 min (they change rarely)
        ttl = 1800 if key.startswith(('soil_','gw_','rev_','geo_')) else 600
        if time.time() - ts < ttl: return val
    return None
def cache_set(key, val):
    _cache[key] = (time.time(), val)

# ══════════════════════════════════════════════════════════════
#  HELPERS
# ══════════════════════════════════════════════════════════════

def get_season():
    return MONTH_TO_SEASON[datetime.now().month]

def get_month():
    return datetime.now().month

def build_row(soil_norm, season_str, n, p, k, ph, temp, humidity, rain):
    """Build the 10-feature input vector for both ML models."""
    try:
        sv = le_soil.transform([soil_norm])[0]
    except:
        sv = le_soil.transform([global_def['soil']])[0]
    try:
        se = le_season.transform([season_str])[0]
    except:
        se = le_season.transform([global_def['season']])[0]
    try:
        wv = le_water.transform([global_def['water']])[0]
    except:
        wv = 0
    return [[sv, se, wv, ph, temp, humidity, rain, n, p, k]]

def score_crop(crop_name, row, all_ovr_probs=None, temp=None, hum=None, rain_mo=None):
    """
    Suitability score (0-100) using RELATIVE + PARAMETER approach.

    OvR raw probabilities are all very small (max ~15%) because each binary
    classifier sees only 1/57 positive samples. So we use RELATIVE RANK
    (percentile among all 57 crops at this location) combined with a
    PARAMETER MATCH score (temp / humidity / rainfall fit).

    Formula: 50% ML percentile rank + 50% parameter match
    This guarantees real variation: top crop at any location scores ~80-90%,
    worst scores ~10-20%, giving farmers a meaningful comparison.
    """
    if crop_name not in crop_list_ovr:
        return 0.0
    if all_ovr_probs is None:
        all_ovr_probs = ovr.predict_proba(row)[0]

    # ML percentile rank (0-100): how this crop ranks among all 57 here
    raw      = float(all_ovr_probs[crop_list_ovr.index(crop_name)])
    ml_rank  = float(np.sum(np.array(all_ovr_probs) <= raw) / len(all_ovr_probs)) * 100

    # Parameter match score (0-100): how many key params pass
    ci = crop_info.get(crop_name, {}) if crop_info else {}
    if ci and temp is not None:
        checks = 0
        if ci.get("temp_min", 0)   <= temp   <= ci.get("temp_max", 99):   checks += 1
        if ci.get("hum_min", 0)    <= hum    <= ci.get("hum_max", 99):    checks += 1
        rain_threshold = ci.get("rain_min", 0) * 0.3   # 30% — allows for irrigation
        if rain_mo is not None and rain_mo >= rain_threshold:              checks += 1
        param_score = (checks / 3) * 100
    else:
        param_score = ml_rank   # fallback: use rank only

    final = round(0.5 * ml_rank + 0.5 * param_score, 1)
    return min(final, 99.0)

def param_check(value, p_min, p_max, ideal_min=None, ideal_max=None, name="", unit=""):
    """Score a single parameter 0–100 with status and explanation."""
    ideal_min = ideal_min or p_min
    ideal_max = ideal_max or p_max
    if value < p_min:
        gap   = p_min - value
        span  = max(p_max - p_min, 1)
        score = max(0, 40 - (gap / span) * 60)
        return {"param": name, "value": value, "unit": unit,
                "score": round(score,1), "status": "too_low",
                "required": f"{p_min}–{p_max} {unit}",
                "ideal":    f"{ideal_min}–{ideal_max} {unit}",
                "message":  f"Too low — needs ≥ {p_min} {unit}",
                "fix":      f"Increase {name} to at least {p_min} {unit}"}
    elif value > p_max:
        gap   = value - p_max
        span  = max(p_max - p_min, 1)
        score = max(0, 40 - (gap / span) * 60)
        return {"param": name, "value": value, "unit": unit,
                "score": round(score,1), "status": "too_high",
                "required": f"{p_min}–{p_max} {unit}",
                "ideal":    f"{ideal_min}–{ideal_max} {unit}",
                "message":  f"Too high — needs ≤ {p_max} {unit}",
                "fix":      f"Reduce {name} below {p_max} {unit}"}
    elif ideal_min <= value <= ideal_max:
        return {"param": name, "value": value, "unit": unit,
                "score": 100.0, "status": "ideal",
                "required": f"{p_min}–{p_max} {unit}",
                "ideal":    f"{ideal_min}–{ideal_max} {unit}",
                "message":  f"Ideal ✅",
                "fix":      None}
    else:
        ratio = ((value - p_min) / (ideal_min - p_min)
                 if value < ideal_min and ideal_min > p_min
                 else (p_max - value) / (p_max - ideal_max)
                 if p_max > ideal_max else 1)
        score = 50 + ratio * 50
        return {"param": name, "value": value, "unit": unit,
                "score": round(score,1), "status": "acceptable",
                "required": f"{p_min}–{p_max} {unit}",
                "ideal":    f"{ideal_min}–{ideal_max} {unit}",
                "message":  f"Acceptable — ideal is {ideal_min}–{ideal_max} {unit}",
                "fix":      None}

def weighted_score(checks: dict) -> float:
    """
    Weighted overall score.
    Weights: temp(25) humidity(20) rain(20) N(10) P(7) K(7) pH(11)
    """
    W = {"temp":25,"humidity":20,"rain":20,"n":10,"p":7,"k":7,"ph":11}
    total_w = ws = 0
    for k, w in W.items():
        if k in checks:
            ws      += checks[k]["score"] * w
            total_w += w
    return round(ws / total_w, 1) if total_w else 0

# ══════════════════════════════════════════════════════════════
#  SOILGRIDS FETCH
# ══════════════════════════════════════════════════════════════

async def fetch_soilgrids(lat: float, lon: float) -> dict:
    """
    Fetch soil nitrogen and pH from ISRIC SoilGrids v2.0 API.
    Citation: Poggio et al. (2021). SoilGrids 2.0. SOIL, 7, 217–240.
              DOI: 10.5194/soil-7-217-2021
    Returns N (kg/ha estimated), P (estimated), K (estimated), pH
    """
    ck = f"soil_{lat:.3f}_{lon:.3f}"
    cached = cache_get(ck)
    if cached: return cached

    url = "https://rest.isric.org/soilgrids/v2.0/properties/query"
    params = {
        "lon": lon, "lat": lat,
        "property": ["nitrogen","phh2o","clay","sand","soc"],
        "depth":    "0-5cm",
        "value":    "mean"
    }
    try:
        async with httpx.AsyncClient(timeout=12) as client:
            r = await client.get(url, params=params,
                                 headers={"User-Agent":"AgroFusion/1.0"})
            data = r.json()
        
        props  = data.get("properties", {}).get("layers", [])
        vals   = {}
        for layer in props:
            name = layer["name"]
            try:
                v = layer["depths"][0]["values"]["mean"]
                if v is not None:
                    vals[name] = v
            except:
                pass

        # SoilGrids units:
        # nitrogen: cg/kg  → divide by 100 → g/kg → × 10 depth(cm) × bulk_density → kg/ha
        # phh2o:    pH×10  → divide by 10
        # clay:     g/kg   → divide by 10 → %
        # sand:     g/kg   → divide by 10 → %
        # soc:      dg/kg  → divide by 10 → g/kg

        nitrogen_gkg = vals.get("nitrogen", 150) / 100   # g/kg
        ph           = vals.get("phh2o",    65)  / 10    # pH units
        clay_pct     = vals.get("clay",     200) / 10    # %
        sand_pct     = vals.get("sand",     500) / 10    # %
        soc_gkg      = vals.get("soc",      10)  / 10    # g/kg (organic carbon)

        # Convert N g/kg → available N kg/ha
        # Standard conversion: N(kg/ha) ≈ N(g/kg) × bulk_density(t/m³) × depth(m) × 1000 × availability_factor
        # Bulk density ~1.3 t/m³, depth 0.2m, availability ~5% of total N is plant-available
        bulk_density = 1.3
        depth_m      = 0.20
        avail_factor = 0.05
        n_kgha = nitrogen_gkg * bulk_density * depth_m * 1000 * avail_factor
        n_kgha = max(20.0, min(200.0, round(n_kgha, 1)))

        # Infer P and K from clay and organic matter (Pearson & Hume 1978 approach)
        # Higher clay → better P/K retention
        clay_factor = clay_pct / 30   # normalised to typical 30% clay
        p_kgha = round(max(20.0, min(100.0, 35 + clay_factor * 15 + soc_gkg * 2)), 1)
        k_kgha = round(max(20.0, min(150.0, 40 + clay_factor * 20 + soc_gkg * 1.5)), 1)

        # Soil texture classification
        if sand_pct > 70:   texture = "sandy"
        elif clay_pct > 40: texture = "clay"
        elif clay_pct > 25: texture = "clay loamy"
        elif sand_pct > 50: texture = "sandy loamy"
        else:                texture = "loamy"

        result = {
            "available":     True,
            "source":        "SoilGrids v2.0 (ISRIC)",
            "citation":      "Poggio et al. (2021). DOI: 10.5194/soil-7-217-2021",
            "n":             n_kgha,
            "p":             p_kgha,
            "k":             k_kgha,
            "ph":            round(ph, 1),
            "clay_pct":      round(clay_pct, 1),
            "sand_pct":      round(sand_pct, 1),
            "texture":       texture,
            "nitrogen_raw":  round(nitrogen_gkg, 3),
            "note":          "N converted from total soil N using standard pedotransfer function"
        }
        cache_set(ck, result)
        return result

    except Exception as e:
        # Fallback: use dataset mean values if SoilGrids is down
        return {
            "available":  False,
            "source":     "Dataset average (SoilGrids unavailable)",
            "error":      str(e),
            "n":          81.3,
            "p":          48.2,
            "k":          56.6,
            "ph":         6.6,
            "texture":    "loamy",
            "clay_pct":   25.0,
            "sand_pct":   40.0,
            "note":       "Using dataset mean values as fallback"
        }

# ══════════════════════════════════════════════════════════════
#  GROUNDWATER FETCH (CGWB API)
# ══════════════════════════════════════════════════════════════

async def fetch_groundwater(district: str = None, state: str = None) -> dict:
    """
    Fetch groundwater depth from CGWB via data.gov.in
    Citation: Central Ground Water Board, Ministry of Jal Shakti, GoI
              nwdp.nwic.gov.in
    """
    ck = f"gw_{state}_{district}"
    cached = cache_get(ck)
    if cached: return cached

    params = {
        "resource_id": "6857c02f-c77e-4576-b349-3e45aacc1c21",
        "limit": 100,
    }
    if district:
        params["filters"] = json.dumps({"DISTRICT_NAME": district.upper()})
    elif state:
        params["filters"] = json.dumps({"STATE_NAME": state.upper()})

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(
                "https://nwdp.nwic.gov.in/dataset_api/api_page",
                params=params,
                headers={"User-Agent":"AgroFusion/1.0"}
            )
            data = r.json()

        records = data.get("result", {}).get("records", [])
        if not records:
            raise ValueError("No records")

        levels = []
        for rec in records:
            for key in ["WATER_LEVEL_MBGL","DEPTH_TO_WATER_LEVEL","WATER_LEVEL","LEVEL_MBGL"]:
                if key in rec:
                    try:
                        v = float(str(rec[key]).replace(",",""))
                        if 0 < v < 200:
                            levels.append(v)
                            break
                    except: pass

        if not levels:
            raise ValueError("Level field not found")

        avg = round(sum(levels)/len(levels), 2)
        result = {
            "available":    True,
            "source":       "CGWB via data.gov.in",
            "citation":     "Central Ground Water Board, Ministry of Jal Shakti, GoI",
            "avg_mbgl":     avg,
            "min_mbgl":     round(min(levels),2),
            "max_mbgl":     round(max(levels),2),
            "stations":     len(levels),
            "district":     district,
            "depth_category": (
                "Shallow (excellent)" if avg <= 5 else
                "Adequate (good)"     if avg <= 10 else
                "Moderate"            if avg <= 20 else
                "Deep (needs irrigation)" if avg <= 30 else
                "Very deep"
            )
        }
        cache_set(ck, result)
        return result

    except Exception as e:
        return {
            "available": False,
            "source":    "CGWB API unavailable",
            "error":     str(e),
            "avg_mbgl":  10.0,
            "note":      "Using moderate depth as default"
        }

# ══════════════════════════════════════════════════════════════
#  WEATHER FETCH
# ══════════════════════════════════════════════════════════════

async def fetch_weather(lat: float, lon: float) -> dict:
    """
    Fetch 7-day weather from Open-Meteo.
    Free, no API key, no signup. open-meteo.com
    """
    ck = f"wx_{lat:.2f}_{lon:.2f}"
    cached = cache_get(ck)
    if cached: return cached

    WMO_DESC = {
        0:"Clear sky", 1:"Mainly clear", 2:"Partly cloudy", 3:"Overcast",
        45:"Foggy", 48:"Icy fog",
        51:"Light drizzle", 53:"Drizzle", 55:"Heavy drizzle",
        61:"Slight rain", 63:"Moderate rain", 65:"Heavy rain",
        71:"Slight snow", 73:"Moderate snow", 75:"Heavy snow",
        80:"Slight showers", 81:"Moderate showers", 82:"Heavy showers",
        95:"Thunderstorm", 96:"Thunderstorm w/ hail", 99:"Heavy thunderstorm",
    }
    WMO_ICON = {
        0:"☀️", 1:"🌤️", 2:"⛅", 3:"☁️",
        45:"🌫️", 48:"🌫️",
        51:"🌦️", 53:"🌦️", 55:"🌧️",
        61:"🌧️", 63:"🌧️", 65:"🌧️",
        71:"🌨️", 73:"🌨️", 75:"❄️",
        80:"🌦️", 81:"🌧️", 82:"⛈️",
        95:"⛈️", 96:"⛈️", 99:"⛈️",
    }

    try:
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude":  lat,
            "longitude": lon,
            "daily": ",".join([
                "temperature_2m_max",
                "temperature_2m_min",
                "precipitation_sum",
                "relative_humidity_2m_max",
                "relative_humidity_2m_min",
                "weathercode",
                "uv_index_max",
            ]),
            "timezone":      "auto",
            "forecast_days": 7,
        }
        async with httpx.AsyncClient(timeout=12) as client:
            r = await client.get(url, params=params,
                                 headers={"User-Agent": "AgroFusion/1.0"})
            data = r.json()

        if "error" in data:
            raise ValueError(data.get("reason", "Open-Meteo error"))

        daily = data["daily"]
        dates = daily.get("time", [])

        days = []
        for i, dt in enumerate(dates):
            tmax  = daily["temperature_2m_max"][i] or 30
            tmin  = daily["temperature_2m_min"][i] or 22
            tavg  = round((tmax + tmin) / 2, 1)
            rain  = daily["precipitation_sum"][i] or 0.0
            hmax  = daily["relative_humidity_2m_max"][i] or 70
            hmin  = daily["relative_humidity_2m_min"][i] or 50
            havg  = round((hmax + hmin) / 2, 1)
            wcode = int(daily["weathercode"][i] or 0)
            uv    = daily["uv_index_max"][i] or 0

            days.append({
                "date":      dt,
                "day_name":  datetime.strptime(dt, "%Y-%m-%d").strftime("%A"),
                "temp_avg":  tavg,
                "temp_min":  tmin,
                "temp_max":  tmax,
                "humidity":  havg,
                "rain_mm":   round(float(rain), 1),
                "condition": WMO_DESC.get(wcode, "Cloudy"),
                "icon":      WMO_ICON.get(wcode, "⛅"),
                "uv":        uv,
                "source":    "Open-Meteo",
            })

        place = await reverse_geocode(lat, lon)
        result = {
            "city":    place.get("city", ""),
            "region":  place.get("state", ""),
            "country": place.get("country", ""),
            "lat":     lat, "lon": lon,
            "days":    days,
            "source":  "Open-Meteo (open-meteo.com)",
        }
        cache_set(ck, result)
        return result

    except Exception as e:
        return {"error": str(e), "days": []}

# ══════════════════════════════════════════════════════════════
#  REVERSE GEOCODE (Nominatim)
# ══════════════════════════════════════════════════════════════

async def reverse_geocode(lat: float, lon: float) -> dict:
    ck = f"rev_{lat:.3f}_{lon:.3f}"
    cached = cache_get(ck)
    if cached: return cached

    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={"lat": lat, "lon": lon, "format": "json", "zoom": 10},
                headers={"User-Agent": "AgroFusion/1.0"}
            )
            data = r.json()

        addr = data.get("address", {})
        result = {
            "city":     addr.get("city") or addr.get("town") or addr.get("village") or "",
            "district": addr.get("county") or addr.get("state_district") or "",
            "state":    addr.get("state", ""),
            "country":  addr.get("country", ""),
        }
        cache_set(ck, result)
        return result
    except:
        return {"city":"","district":"","state":"","country":""}

async def geocode(q: str) -> dict:
    ck = f"geo_{q.lower()}"
    cached = cache_get(ck)
    if cached: return cached

    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": q, "format": "json", "limit": 1},
                headers={"User-Agent": "AgroFusion/1.0"}
            )
            data = r.json()

        if not data:
            raise ValueError("Location not found")

        result = {
            "lat":     float(data[0]["lat"]),
            "lon":     float(data[0]["lon"]),
            "display": data[0]["display_name"]
        }
        cache_set(ck, result)
        return result
    except Exception as e:
        return {"error": str(e)}

# ══════════════════════════════════════════════════════════════
#  LOCATION SUITABILITY (ML)
# ══════════════════════════════════════════════════════════════

def run_location_suitability(soil: dict, weather_today: dict, gw: dict) -> dict:
    """
    Run OvR model on ALL 57 crops using location's soil + today's weather.
    Returns suitability summary for this location.
    """
    if not ovr or not crop_list_ovr:
        return {"error": "Model not loaded"}

    n   = soil["n"];   p  = soil["p"];  k  = soil["k"];  ph = soil["ph"]
    temp = weather_today.get("temp_avg", 28)
    hum  = weather_today.get("humidity", 70)
    rain = weather_today.get("rain_mm",  2) * 30  # daily → monthly estimate

    season = get_season()
    row    = build_row(soil["texture"], season, n, p, k, ph, temp, hum, rain)

    if not all(v is not None for v in row[0]):
        return {"error": "Invalid input values"}

    all_probs = ovr.predict_proba(row)[0]

    scores = []
    for crop in crop_list_ovr:
        final = score_crop(crop, row, all_probs,
                           temp=temp, hum=hum, rain_mo=rain)
        info  = crop_info.get(crop, {})
        scores.append({
            "crop":        crop,
            "score":       final,
            "season":      info.get("season",""),
            "flexibility": info.get("flexibility",""),
            "type":        info.get("type",""),
        })

    scores.sort(key=lambda x: -x["score"])
    # Thresholds calibrated to new relative scoring
    suitable   = [s for s in scores if s["score"] >= 65]
    moderate   = [s for s in scores if 45 <= s["score"] < 65]
    unsuitable = [s for s in scores if s["score"] < 45]

    # Location grade — calibrated to new relative scoring
    # With relative scoring, most locations will have 3-15 suitable crops
    n_suit = len(suitable)
    n_mod  = len(moderate)
    if n_suit >= 10:
        grade, color, label = "A", "green",  "Excellent farming zone"
    elif n_suit >= 6:
        grade, color, label = "B", "green",  "Good farming zone"
    elif n_suit >= 3:
        grade, color, label = "C", "yellow", "Moderate — select crops carefully"
    elif n_suit + n_mod >= 5:
        grade, color, label = "D", "orange", "Limited options — few crops suit here"
    else:
        grade, color, label = "F", "red",    "Very poor conditions for farming"

    # Best crop categories for this location
    cat_counts = {}
    for s in suitable:
        t = s["type"]
        cat_counts[t] = cat_counts.get(t, 0) + 1

    # Group ALL scored crops by season for frontend display
    def enrich(s):
        ci = crop_info.get(s["crop"], {})
        return {**s, "display": s["crop"].title(),
                "label": ("✅ Suitable" if s["score"]>=65 else
                          "👍 Good"     if s["score"]>=50 else
                          "⚠️ Moderate" if s["score"]>=38 else "🔶 Weak")}

    by_season = {
        "zaid":   sorted([enrich(s) for s in scores if s["season"]=="zaid"],   key=lambda x:-x["score"]),
        "kharif": sorted([enrich(s) for s in scores if s["season"]=="kharif"], key=lambda x:-x["score"]),
        "rabi":   sorted([enrich(s) for s in scores if s["season"]=="rabi"],   key=lambda x:-x["score"]),
    }

    return {
        "grade":           grade,
        "color":           color,
        "label":           label,
        "suitable_count":  n_suit,
        "moderate_count":  len(moderate),
        "unsuitable_count":len(unsuitable),
        "top_suitable":    suitable[:8],
        "top_moderate":    moderate[:6],
        "by_season":       by_season,
        "category_summary":cat_counts,
        "soil_used":       soil,
        "groundwater":     gw,
        "season_now":      season,
        "season_display":  SEASON_DISPLAY[season],
    }

# ══════════════════════════════════════════════════════════════
#  CROP ANALYSIS (full 7-day)
# ══════════════════════════════════════════════════════════════

def analyze_crop(crop_name: str, weather_days: list, soil: dict, gw: dict) -> dict:
    """
    Full crop analysis across 7 weather days.
    Returns: season check, per-day scores, best day, parameter breakdown.
    """
    cn   = crop_name.strip().lower()
    info = crop_info.get(cn)
    if not info:
        return {"error": f"Crop '{crop_name}' not found"}

    today_season = get_season()
    crop_season  = info["season"]
    is_flexible  = info["flexibility"] == "flexible"

    # ── SEASON CHECK ─────────────────────────────────────────
    season_pass = is_flexible or (today_season == crop_season)
    month_now   = get_month()

    if not season_pass:
        # Calculate months until correct sowing window
        sow_months = {"kharif":[6,7], "rabi":[10,11], "zaid":[3,4]}
        targets    = sow_months.get(crop_season, [])
        months_until = []
        for m in targets:
            diff = (m - month_now) % 12
            if diff == 0: diff = 12
            months_until.append({"month": MONTH_NAMES[m], "months_away": diff})
        months_until.sort(key=lambda x: x["months_away"])

        return {
            "crop":           crop_name.title(),
            "season_pass":    False,
            "is_flexible":    False,
            "crop_season":    crop_season,
            "crop_season_display": SEASON_DISPLAY[crop_season],
            "today_season":   today_season,
            "today_month":    MONTH_NAMES[month_now],
            "verdict":        "Wrong Season ❌",
            "verdict_color":  "red",
            "message": (
                f"{crop_name.title()} is a {crop_season.upper()} crop. "
                f"Today is {MONTH_NAMES[month_now]} ({today_season.upper()} season). "
                f"This crop cannot be grown in the current season."
            ),
            "advice":         SEASON_SOW_ADVICE[crop_season],
            "months_until_sow": months_until,
            "level2_skipped": True,
        }

    # ── LEVEL 2: PARAMETER ANALYSIS PER DAY ──────────────────
    season_for_model = crop_season  # use crop's own season for ML scoring
    n   = soil["n"]; p = soil["p"]; k = soil["k"]; ph = soil["ph"]

    day_results = []
    for day in weather_days:
        temp = day["temp_avg"]
        hum  = day["humidity"]
        rain = day["rain_mm"] * 30  # daily → monthly

        row   = build_row(soil["texture"], season_for_model, n, p, k, ph, temp, hum, rain)
        probs = ovr.predict_proba(row)[0]
        ml_score = score_crop(cn, row, probs, temp=temp, hum=hum, rain_mo=rain)

        # Per-parameter checks
        checks = {
            "temp": param_check(temp, info["temp_min"], info["temp_max"],
                                info["temp_ideal_min"], info["temp_ideal_max"],
                                "Temperature","°C"),
            "humidity": param_check(hum, info["hum_min"], info["hum_max"],
                                    info["hum_ideal_min"], info["hum_ideal_max"],
                                    "Humidity","%"),
            "rain": param_check(rain, info["rain_min"], info["rain_max"],
                                info["rain_ideal_min"], info["rain_ideal_max"],
                                "Rainfall (monthly)","mm"),
            "n":  param_check(n,  info["n_min"],  info["n_max"],  name="Nitrogen",   unit="kg/ha"),
            "p":  param_check(p,  info["p_min"],  info["p_max"],  name="Phosphorus", unit="kg/ha"),
            "k":  param_check(k,  info["k_min"],  info["k_max"],  name="Potassium",  unit="kg/ha"),
            "ph": param_check(ph, info["ph_min"], info["ph_max"], name="Soil pH",    unit=""),
        }

        param_score_val = weighted_score(checks)

        # Combined = 50% relative ML score + 50% weighted parameter detail
        # ml_score already uses relative rank so scores spread naturally
        combined = round(0.5 * ml_score + 0.5 * param_score_val, 1)

        # Verdict — calibrated to new scoring range
        if combined >= 68:
            verdict, vcolor = "Highly Suitable ✅", "green"
        elif combined >= 55:
            verdict, vcolor = "Suitable ✅", "green"
        elif combined >= 42:
            verdict, vcolor = "Moderate ⚠️", "yellow"
        elif combined >= 30:
            verdict, vcolor = "Marginal 🔶", "orange"
        else:
            verdict, vcolor = "Not Suitable ❌", "red"

        # Failing parameters
        failing = [v for v in checks.values() if v["status"] in ("too_low","too_high")]
        passing = [v for v in checks.values() if v["status"] in ("ideal","acceptable")]

        day_results.append({
            **day,
            "ml_score":        ml_score,
            "param_score":     param_score_val,
            "combined_score":  combined,
            "verdict":         verdict,
            "verdict_color":   vcolor,
            "checks":          checks,
            "failing_params":  failing,
            "passing_params":  [p["param"] for p in passing],
            "n_failing":       len(failing),
        })

    # ── BEST DAY ─────────────────────────────────────────────
    scored = [d for d in day_results if d["n_failing"] == 0]
    if not scored:
        scored = day_results  # all have issues; pick least bad
    best_day = max(scored, key=lambda d: d["combined_score"])

    # Mark best/worst
    all_scores = [d["combined_score"] for d in day_results]
    for d in day_results:
        d["is_best"]  = d["date"] == best_day["date"]
        d["is_worst"] = d["combined_score"] == min(all_scores)

    # ── Overall verdict ────────────────────────────────────────
    avg_score = round(sum(d["combined_score"] for d in day_results) / len(day_results), 1)
    best_score = best_day["combined_score"]

    if best_score >= 68:
        overall = "Crop can be grown here ✅"
        oc      = "green"
    elif best_score >= 55:
        overall = "Crop can be grown with care ✅"
        oc      = "green"
    elif best_score >= 42:
        overall = "Moderate — manageable with irrigation ⚠️"
        oc      = "yellow"
    elif best_score >= 30:
        overall = "Marginal — significant challenges 🔶"
        oc      = "orange"
    else:
        overall = "Not recommended for this location ❌"
        oc      = "red"

    # Groundwater suitability for this crop
    gw_depth  = gw.get("avg_mbgl", 10)
    water_src = info.get("water_source","")
    if water_src == "rainfed" and gw_depth > 20:
        gw_note = "⚠️ This is a rainfed crop but groundwater is deep — ensure sufficient rainfall"
    elif water_src == "irrigated" and gw_depth <= 10:
        gw_note = "✅ Shallow groundwater supports irrigation needs"
    elif gw_depth > 25:
        gw_note = "⚠️ Deep groundwater — irrigation infrastructure needed"
    else:
        gw_note = "✅ Groundwater adequate for this crop"

    return {
        "crop":               crop_name.title(),
        "crop_type":          info["type"],
        "season_pass":        True,
        "is_flexible":        is_flexible,
        "crop_season":        crop_season,
        "crop_season_display":SEASON_DISPLAY[crop_season],
        "today_season":       today_season,
        "flexibility_label":  "🔄 Flexible (Vegetables / Irrigated)" if is_flexible else f"🌾 Seasonal ({crop_season.title()})",
        "overall_verdict":    overall,
        "overall_color":      oc,
        "avg_score":          avg_score,
        "best_day":           best_day,
        "days":               day_results,
        "soil":               soil,
        "groundwater":        gw,
        "groundwater_note":   gw_note,
        "ideal_ranges": {
            "temp":     f"{info['temp_ideal_min']}–{info['temp_ideal_max']}°C",
            "humidity": f"{info['hum_ideal_min']}–{info['hum_ideal_max']}%",
            "rainfall": f"{info['rain_ideal_min']}–{info['rain_ideal_max']}mm/month",
            "n":        f"{info['n_min']}–{info['n_max']} kg/ha",
            "p":        f"{info['p_min']}–{info['p_max']} kg/ha",
            "k":        f"{info['k_min']}–{info['k_max']} kg/ha",
            "ph":       f"{info['ph_min']}–{info['ph_max']}",
        },
        "message": (
            f"Best day to plant: {best_day['day_name']} {best_day['date']} "
            f"with a suitability score of {best_day['combined_score']}%"
        ) if best_score >= 35 else (
            f"Current conditions are not suitable for {crop_name.title()}. "
            f"Best available day scores only {best_score}%."
        )
    }

# ══════════════════════════════════════════════════════════════
#  FASTAPI APP
# ══════════════════════════════════════════════════════════════

app = FastAPI(title="AgroFusion API", version="3.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/geocode")
async def api_geocode(q: str = Query(..., description="City or place name")):
    """Convert city name → lat/lon using Nominatim (OpenStreetMap)."""
    result = await geocode(q)
    if "error" in result:
        return {"error": result["error"]}
    return result


@app.get("/reverse")
async def api_reverse(lat: float, lon: float):
    """Convert lat/lon → city, district, state using Nominatim."""
    return await reverse_geocode(lat, lon)


@app.get("/location-check")
async def api_location_check(lat: float, lon: float):
    """
    Full location suitability check:
    1. Fetch soil NPK + pH from SoilGrids (ISRIC)
    2. Fetch groundwater depth from CGWB
    3. Get today's weather
    4. Run OvR ML model on all 57 crops
    5. Return location grade + suitable crop list
    """
    # Run all 3 fetches in parallel
    place, soil, weather = await asyncio.gather(
        reverse_geocode(lat, lon),
        fetch_soilgrids(lat, lon),
        fetch_weather(lat, lon),
    )
    gw = await fetch_groundwater(
        district=place.get("district",""),
        state=place.get("state","")
    )

    # Today's weather (first day)
    today_wx = weather["days"][0] if weather.get("days") else {"temp_avg":28,"humidity":70,"rain_mm":2}

    suitability = run_location_suitability(soil, today_wx, gw)

    return {
        "location":    place,
        "lat":         lat,
        "lon":         lon,
        "soil":        soil,
        "groundwater": gw,
        "weather_today": today_wx,
        "suitability": suitability,
        "season_now":  get_season(),
        "month_now":   MONTH_NAMES[get_month()],
    }


@app.get("/weather")
async def api_weather(lat: float, lon: float):
    """Fetch 7-day weather forecast from WeatherAPI.com."""
    return await fetch_weather(lat, lon)


@app.get("/analyze")
async def api_analyze(
    lat:  float = Query(...),
    lon:  float = Query(...),
    crop: str   = Query(..., description="Crop name e.g. rice, wheat, chillies"),
):
    """
    Full crop analysis:
    - Season suitability check (strict for kharif/rabi, relaxed for zaid)
    - 7-day parameter scoring (temp, humidity, rain, N, P, K, pH)
    - Best day to plant recommendation
    - Why suitable/not for each parameter
    """
    # Fetch all data in parallel
    soil, weather, place = await asyncio.gather(
        fetch_soilgrids(lat, lon),
        fetch_weather(lat, lon),
        reverse_geocode(lat, lon),
    )
    gw = await fetch_groundwater(
        district=place.get("district",""),
        state=place.get("state","")
    )

    if "error" in weather:
        return {"error": f"Weather fetch failed: {weather['error']}"}

    result = analyze_crop(crop, weather["days"], soil, gw)
    result["location"]      = place
    result["weather_city"]  = weather.get("city","")
    return result


@app.get("/crops")
async def api_crops():
    """List all 57 crops with season, flexibility, and type."""
    if not crop_info:
        return {"error": "crop_info not loaded"}
    by_season = {"kharif":[], "rabi":[], "zaid":[]}
    for crop, info in sorted(crop_info.items()):
        entry = {
            "name":        crop,
            "display":     crop.title(),
            "season":      info["season"],
            "flexibility": info["flexibility"],
            "type":        info["type"],
            "label":       ("🔄 Flexible" if info["flexibility"]=="flexible"
                            else f"🌾 {info['season'].title()}"),
        }
        s = info["season"]
        if s in by_season:
            by_season[s].append(entry)
    return {
        "by_season": by_season,
        "total":     len(crop_info),
        "season_now":get_season(),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000, reload=False)