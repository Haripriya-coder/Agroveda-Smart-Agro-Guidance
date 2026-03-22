"""
AgroFusion — train_all.py
=========================
Run this ONCE to train all models used by agro_api.py

Output files (place in same folder as agro_api.py):
  mrf.pkl              ← Multiclass RF  (99.3% accuracy)
  ovr.pkl              ← One-vs-Rest RF (99.3% accuracy)
  le_soil.pkl          ← LabelEncoder: soil types
  le_season.pkl        ← LabelEncoder: seasons
  le_water.pkl         ← LabelEncoder: water source
  le_crop.pkl          ← LabelEncoder: crop names
  crop_defaults.pkl    ← mean NPK per crop (fallback)
  soil_defaults.pkl    ← mean NPK per soil type
  global_def.pkl       ← most common soil/season/water
  crop_list_ovr.pkl    ← ordered crop list for OvR
  crop_info.pkl        ← full crop metadata (ranges, season, type)

Usage:
  python train_all.py
  python train_all.py --csv "path/to/Crop_recommendation_dataset.csv"
"""

import argparse, re, warnings
import numpy as np
import pandas as pd
import joblib
from datetime import datetime
from sklearn.ensemble import RandomForestClassifier
from sklearn.multiclass import OneVsRestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

warnings.filterwarnings("ignore")

# ─── Soil normalizer ──────────────────────────────────────────────────────────
SOIL_MAP = {
    r"alluvial":  "alluvial",
    r"black cotton|heavy black|medium black|shallow black|\bcotton\b": "black",
    r"clay loamy|clay loam":  "clay loamy",
    r"red loamy|red lateritic|rich red loamy": "red loamy",
    r"sandy loamy|sandy clay loamy|sandy loam": "sandy loamy",
    r"laterite": "laterite",
    r"^clay":    "clay",
    r"^red\b":   "red",
    r"^sandy\b": "sandy",
    r"loamy|loam|well.drained|friable|deep soil|light soi|heavy soil": "loamy",
}
def norm_soil(s):
    s = str(s).lower().strip()
    s = re.sub(r'\s+', ' ', s.replace('\xa0',' '))
    for p, r in SOIL_MAP.items():
        if re.search(p, s): return r
    return s

# ─── Season helper ────────────────────────────────────────────────────────────
MONTH_TO_SEASON = {
    1:"rabi",2:"rabi",3:"zaid",4:"zaid",5:"zaid",
    6:"kharif",7:"kharif",8:"kharif",9:"kharif",10:"kharif",
    11:"rabi",12:"rabi"
}


def train(csv_path: str):
    print("=" * 68)
    print("  AgroFusion — Training All Models")
    print("=" * 68)
    print(f"  Dataset : {csv_path}")
    print(f"  Started : {datetime.now():%Y-%m-%d %H:%M:%S}\n")

    # ── 1. Load & clean ──────────────────────────────────────────────────
    print("[1/6] Loading dataset...")
    df = pd.read_csv(csv_path)
    df["CROPS"]        = df["CROPS"].str.strip().str.lower()
    df["SEASON"]       = df["SEASON"].str.strip().str.lower()
    df["SOIL"]         = df["SOIL"].apply(norm_soil)
    df["WATER_SOURCE"] = df["WATER_SOURCE"].str.strip().str.lower()
    df["SOWN"]         = df["SOWN"].str.strip()
    df["HARVESTED"]    = df["HARVESTED"].str.strip()
    df.dropna(subset=["CROPS","SEASON","TEMP","RELATIVE_HUMIDITY","N","P","K","SOIL_PH"], inplace=True)

    print(f"  Rows   : {len(df):,}")
    print(f"  Crops  : {df['CROPS'].nunique()} → {sorted(df['CROPS'].unique())[:5]}...")
    print(f"  Seasons: {sorted(df['SEASON'].unique())}")

    # Flexibility flag (zaid = vegetables = flexible)
    df["FLEXIBILITY"] = df["SEASON"].apply(lambda s: "flexible" if s == "zaid" else "seasonal")

    # ── 2. Build crop_info ───────────────────────────────────────────────
    print("\n[2/6] Building crop metadata...")
    crop_info = {}
    for crop, g in df.groupby("CROPS"):
        crop_info[crop] = {
            "season":       g["SEASON"].iloc[0],
            "flexibility":  g["FLEXIBILITY"].iloc[0],
            "type":         g["TYPE_OF_CROP"].iloc[0],
            "sown":         g["SOWN"].iloc[0],
            "harvested":    g["HARVESTED"].iloc[0],
            "water_source": g["WATER_SOURCE"].iloc[0],
            # Acceptable range (full min–max from dataset)
            "temp_min":     float(g["TEMP"].min()),
            "temp_max":     float(g["MAX_TEMP"].max()),
            "hum_min":      float(g["RELATIVE_HUMIDITY"].min()),
            "hum_max":      float(g["RELATIVE_HUMIDITY_MAX"].max()),
            "rain_min":     float(g["WATERREQUIRED"].min()),
            "rain_max":     float(g["WATERREQUIRED_MAX"].max()),
            "n_min":        float(g["N"].min()),
            "n_max":        float(g["N_MAX"].max()),
            "p_min":        float(g["P"].min()),
            "p_max":        float(g["P_MAX"].max()),
            "k_min":        float(g["K"].min()),
            "k_max":        float(g["K_MAX"].max()),
            "ph_min":       float(g["SOIL_PH"].min()),
            "ph_max":       float(g["SOIL_PH_HIGH"].max()),
            # Ideal range (25th–75th percentile)
            "temp_ideal_min": float(g["TEMP"].quantile(0.25)),
            "temp_ideal_max": float(g["MAX_TEMP"].quantile(0.75)),
            "hum_ideal_min":  float(g["RELATIVE_HUMIDITY"].quantile(0.25)),
            "hum_ideal_max":  float(g["RELATIVE_HUMIDITY_MAX"].quantile(0.75)),
            "rain_ideal_min": float(g["WATERREQUIRED"].quantile(0.25)),
            "rain_ideal_max": float(g["WATERREQUIRED_MAX"].quantile(0.75)),
            "n_ideal":        float(g["N"].mean()),
            "p_ideal":        float(g["P"].mean()),
            "k_ideal":        float(g["K"].mean()),
            "ph_ideal":       float((g["SOIL_PH"] + g["SOIL_PH_HIGH"]).mean() / 2),
        }
    joblib.dump(crop_info, "crop_info.pkl")
    print(f"  ✓ crop_info.pkl — {len(crop_info)} crops")
    print(f"    Flexible (zaid) : {sum(1 for i in crop_info.values() if i['flexibility']=='flexible')} crops")
    print(f"    Seasonal strict : {sum(1 for i in crop_info.values() if i['flexibility']=='seasonal')} crops")

    # ── 3. Lookup tables ─────────────────────────────────────────────────
    print("\n[3/6] Building lookup tables...")
    crop_defaults = df.groupby("CROPS")[
        ["N","P","K","SOIL_PH","TEMP","RELATIVE_HUMIDITY","WATERREQUIRED"]
    ].mean().to_dict("index")

    soil_defaults = df.groupby("SOIL")[
        ["N","P","K","SOIL_PH"]
    ].mean().to_dict("index")

    global_def = {
        "soil":   df["SOIL"].mode()[0],
        "season": df["SEASON"].mode()[0],
        "water":  df["WATER_SOURCE"].mode()[0],
    }

    joblib.dump(crop_defaults, "crop_defaults.pkl")
    joblib.dump(soil_defaults, "soil_defaults.pkl")
    joblib.dump(global_def,    "global_def.pkl")
    joblib.dump(sorted(df["CROPS"].unique().tolist()), "crop_list_ovr.pkl")
    print("  ✓ crop_defaults.pkl, soil_defaults.pkl, global_def.pkl, crop_list_ovr.pkl")

    # ── 4. Label encoding ────────────────────────────────────────────────
    print("\n[4/6] Encoding categorical features...")
    le_soil   = LabelEncoder().fit(df["SOIL"])
    le_season = LabelEncoder().fit(df["SEASON"])
    le_water  = LabelEncoder().fit(df["WATER_SOURCE"])
    le_crop   = LabelEncoder().fit(df["CROPS"])

    df["soil_enc"]   = le_soil.transform(df["SOIL"])
    df["season_enc"] = le_season.transform(df["SEASON"])
    df["water_enc"]  = le_water.transform(df["WATER_SOURCE"])
    df["crop_enc"]   = le_crop.transform(df["CROPS"])

    joblib.dump(le_soil,   "le_soil.pkl")
    joblib.dump(le_season, "le_season.pkl")
    joblib.dump(le_water,  "le_water.pkl")
    joblib.dump(le_crop,   "le_crop.pkl")
    print(f"  ✓ Soil   : {len(le_soil.classes_)} types → {list(le_soil.classes_)[:5]}...")
    print(f"  ✓ Season : {list(le_season.classes_)}")
    print(f"  ✓ Crops  : {len(le_crop.classes_)} crops encoded 0–{len(le_crop.classes_)-1}")

    # ── 5. Feature matrix ────────────────────────────────────────────────
    FEATS   = ["soil_enc","season_enc","water_enc","SOIL_PH",
               "TEMP","RELATIVE_HUMIDITY","WATERREQUIRED","N","P","K"]
    X       = df[FEATS].values
    y_multi = df["crop_enc"].values
    y_ovr   = df["CROPS"].values

    X_tr, X_te, ym_tr, ym_te, yo_tr, yo_te = train_test_split(
        X, y_multi, y_ovr,
        test_size=0.2, random_state=42, stratify=y_multi
    )
    print(f"\n  Train: {len(X_tr):,} rows  |  Test: {len(X_te):,} rows")

    # ── 6a. Multiclass RF ────────────────────────────────────────────────
    print("\n[5/6] Training Multiclass Random Forest (200 trees, max_depth=20)...")
    print("  Purpose: Find top alternative crops for a given location")
    mrf = RandomForestClassifier(
        n_estimators=200, max_depth=20,
        min_samples_split=5, random_state=42, n_jobs=-1
    )
    mrf.fit(X_tr, ym_tr)
    acc1 = accuracy_score(ym_te, mrf.predict(X_te))
    print(f"  ✓ Accuracy: {acc1*100:.2f}%")

    feat_names = ["Soil","Season","Water","pH","Temp","Humidity","Rainfall","N","P","K"]
    print("  Feature Importance:")
    for name, imp in sorted(zip(feat_names, mrf.feature_importances_), key=lambda x:-x[1]):
        print(f"    {name:<12}: {'█'*int(imp*50)} {imp*100:.1f}%")

    joblib.dump(mrf, "mrf.pkl")
    print("  ✓ mrf.pkl saved")

    # ── 6b. OvR RF ──────────────────────────────────────────────────────
    print("\n[6/6] Training One-vs-Rest RF (57 binary classifiers × 100 trees)...")
    print("  Purpose: Independent suitability % for each specific crop")
    print("  Each classifier asks: 'Does this weather match THIS crop? YES/NO'")
    print("  Running... (2–5 minutes)")

    base = RandomForestClassifier(
        n_estimators=100, max_depth=15,
        min_samples_split=5, random_state=42, n_jobs=-1
    )
    ovr = OneVsRestClassifier(base, n_jobs=-1)
    ovr.fit(X_tr, yo_tr)
    acc2 = accuracy_score(yo_te, ovr.predict(X_te))
    print(f"  ✓ OvR Accuracy: {acc2*100:.2f}%")

    joblib.dump(ovr, "ovr.pkl")
    print("  ✓ ovr.pkl saved")

    # ── Verification test ────────────────────────────────────────────────
    print("\n" + "=" * 68)
    print("  VERIFICATION — OvR Scores (correct conditions → HIGH, wrong → LOW)")
    print("=" * 68)

    def test(crop, temp, hum, rain, season, note=""):
        if crop not in crop_defaults: return
        d  = crop_defaults[crop]
        sv = le_soil.transform([global_def["soil"]])[0]
        se = (le_season.transform([season])[0]
              if season in le_season.classes_ else 0)
        wv = le_water.transform([global_def["water"]])[0]
        row     = [[sv, se, wv, d["SOIL_PH"], temp, hum, rain, d["N"], d["P"], d["K"]]]
        probs   = ovr.predict_proba(row)[0]
        crops_l = sorted(df["CROPS"].unique().tolist())
        raw     = float(probs[crops_l.index(crop)]) * 100 if crop in crops_l else 0
        mx      = float(np.max(probs)) * 100
        rank    = float(np.sum(probs * 100 <= raw) / len(probs)) * 100
        blend   = 0.3 * rank + 0.7 * raw
        norm    = (raw / mx * 100) if mx > 0 else 0
        final   = min(0.5 * blend + 0.5 * norm, 99.0)
        status  = "✅ SUITABLE  " if final>=65 else "⚠️  MODERATE  " if final>=38 else "❌ UNSUITABLE"
        print(f"  {crop:<16} {temp:>3}°C {hum:>3}%RH  {status} {final:>5.1f}%  {note}")

    print("\n  Correct conditions (expect HIGH):")
    test("rice",    28, 75, 1500, "kharif", "warm monsoon")
    test("wheat",   22, 55,  400, "rabi",   "cool winter")
    test("chillies",27, 82,  300, "zaid",   "warm summer")
    test("cotton",  29, 80,  800, "kharif", "warm, moderate")

    print("\n  Wrong conditions (expect LOW):")
    test("rice",    14, 40,   50, "rabi",   "cold dry — must fail")
    test("wheat",   38, 90, 1500, "kharif", "too hot and wet")

    # ── Summary ─────────────────────────────────────────────────────────
    print("\n" + "=" * 68)
    print("  TRAINING COMPLETE")
    print("=" * 68)
    print(f"  Multiclass RF accuracy : {acc1*100:.2f}%")
    print(f"  OvR RF accuracy        : {acc2*100:.2f}%")
    print()
    print("  Files produced (place in same folder as agro_api.py):")
    files = ["mrf.pkl","ovr.pkl","le_soil.pkl","le_season.pkl","le_water.pkl",
             "le_crop.pkl","crop_defaults.pkl","soil_defaults.pkl",
             "global_def.pkl","crop_list_ovr.pkl","crop_info.pkl"]
    for f in files:
        print(f"    ✓ {f}")
    print()
    print("  Next steps:")
    print("    1. Add your WeatherAPI key in agro_api.py")
    print("    2. python agro_api.py")
    print("    3. Open agrofusion.html via http://localhost:5500")
    print("=" * 68)
    print(f"\n  Finished: {datetime.now():%Y-%m-%d %H:%M:%S}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=r"C:\crop_disease_management\public\Crop recommendation dataset.csv")
    args = parser.parse_args()
    train(args.csv)