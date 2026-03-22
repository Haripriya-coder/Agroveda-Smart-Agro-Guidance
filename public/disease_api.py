import os, sys, io, json, base64, traceback, warnings
warnings.filterwarnings("ignore")

import torch
import mysql.connector
from PIL import Image
from pathlib import Path
from flask import Flask, request, jsonify, session
from flask_cors import CORS
from transformers import ViTForImageClassification, ViTImageProcessor
from torchvision.transforms import (CenterCrop, Compose, Normalize, Resize, ToTensor)

app = Flask(__name__)
app.secret_key = "tn_farmer_secret_2024_v2"   # same as app.py
CORS(app, supports_credentials=True)

MODEL_PATH = "./plant_vit_final"

DB_CONFIG = {
    "host":     "localhost",
    "user":     "root",
    "password": "root",
    "database": "plant_disease_db"
}

# Runtime cache: model label → disease_key (built at startup from DB + smart matching)
CLASS_KEY_CACHE = {}

# ── Keyword fragments used for fuzzy matching ──────────────────
# Each entry: list of keywords that must ALL appear in the model label (lowercased)
# to map to that disease_key
KEYWORD_MAP = [
    # Tomato
    (["tomato", "bacterial", "spot"],                       "tomato_bacterial_spot"),
    (["tomato", "early", "blight"],                         "tomato_early_blight"),
    (["tomato", "late", "blight"],                          "tomato_late_blight"),
    (["tomato", "leaf", "mold"],                            "tomato_leaf_mold"),
    (["tomato", "septoria"],                                "tomato_septoria_leaf_spot"),
    (["tomato", "spider"],                                  "tomato_spider_mite"),
    (["tomato", "target"],                                  "tomato_target_spot"),
    (["tomato", "yellow", "curl"],                          "tomato_yellow_leaf_curl"),
    (["tomato", "ylcv"],                                    "tomato_yellow_leaf_curl"),
    (["tomato", "mosaic"],                                  "tomato_mosaic_virus"),
    (["tomato", "healthy"],                                 "tomato_healthy"),
    # Potato
    (["potato", "early", "blight"],                         "potato_early_blight"),
    (["potato", "late", "blight"],                          "potato_late_blight"),
    (["potato", "healthy"],                                 "potato_healthy"),
    # Pepper
    (["pepper", "bacterial", "spot"],                       "pepper_bacterial_spot"),
    (["pepper", "healthy"],                                 "pepper_healthy"),
    # Corn / Maize
    (["corn", "rust"],                                      "corn_common_rust"),
    (["maize", "rust"],                                     "corn_common_rust"),
    (["corn", "gray"],                                      "corn_gray_leaf_spot"),
    (["corn", "grey"],                                      "corn_gray_leaf_spot"),
    (["maize", "gray"],                                     "corn_gray_leaf_spot"),
    (["corn", "northern"],                                  "corn_northern_blight"),
    (["corn", "blight"],                                    "corn_northern_blight"),
    (["maize", "blight"],                                   "corn_northern_blight"),
    (["corn", "healthy"],                                   "corn_healthy"),
    (["maize", "healthy"],                                  "corn_healthy"),
    # Grape
    (["grape", "black", "rot"],                             "grape_black_rot"),
    (["grape", "esca"],                                     "grape_esca"),
    (["grape", "measles"],                                  "grape_esca"),
    (["grape", "blight"],                                   "grape_leaf_blight"),
    (["grape", "isariopsis"],                               "grape_leaf_blight"),
    (["grape", "healthy"],                                  "grape_healthy"),
    # Apple
    (["apple", "scab"],                                     "apple_scab"),
    (["apple", "black", "rot"],                             "apple_black_rot"),
    (["apple", "cedar"],                                    "apple_cedar_rust"),
    (["apple", "rust"],                                     "apple_cedar_rust"),
    (["apple", "healthy"],                                  "apple_healthy"),
    # Strawberry
    (["strawberry", "scorch"],                              "strawberry_leaf_scorch"),
    (["strawberry", "healthy"],                             "strawberry_healthy"),
    # Peach
    (["peach", "bacterial"],                                "peach_bacterial_spot"),
    (["peach", "healthy"],                                  "peach_healthy"),
    # Cherry
    (["cherry", "powdery"],                                 "cherry_powdery_mildew"),
    (["cherry", "mildew"],                                  "cherry_powdery_mildew"),
    (["cherry", "healthy"],                                 "cherry_healthy"),
    # Soybean
    (["soybean", "healthy"],                                "soybean_healthy"),
    # Squash
    (["squash", "powdery"],                                 "squash_powdery_mildew"),
    (["squash", "mildew"],                                  "squash_powdery_mildew"),
]

def label_to_disease_key(class_name):
    """
    Convert any ViT model label to a disease_key.
    Strategy:
      1. Check runtime cache (already resolved labels)
      2. Exact match against KEYWORD_MAP
      3. Keyword fuzzy match
      4. Try direct DB lookup by normalizing the label itself
    """
    # 1. Cache hit
    if class_name in CLASS_KEY_CACHE:
        return CLASS_KEY_CACHE[class_name]

    label_lower = class_name.lower()
    # Normalize separators so "Tomato___Early_blight" → "tomato early blight"
    normalized = label_lower.replace("___", " ").replace("__", " ").replace("_", " ") \
                             .replace(",", " ").replace("(", " ").replace(")", " ")

    for keywords, disease_key in KEYWORD_MAP:
        if all(kw in normalized for kw in keywords):
            CLASS_KEY_CACHE[class_name] = disease_key
            print(f"  Mapped '{class_name}' → '{disease_key}' (keyword match)")
            return disease_key

   
    words = [w for w in normalized.split() if w not in
             ("including","sour","bell","maize","the","a","an","of","and","or")]
    candidate = "_".join(words[:4])   

    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT disease_key FROM diseases
            WHERE disease_key LIKE %s
               OR LOWER(disease_name) LIKE %s
               OR LOWER(display_name) LIKE %s
            LIMIT 1
        """, (f"%{candidate}%", f"%{candidate}%", f"%{candidate}%"))
        row = cur.fetchone()
        cur.close(); conn.close()
        if row:
            CLASS_KEY_CACHE[class_name] = row["disease_key"]
            print(f" Mapped '{class_name}' → '{row['disease_key']}' (DB LIKE match)")
            return row["disease_key"]
    except Exception as e:
        print(f" DB match error: {e}")

    print(f" No mapping found for '{class_name}' (normalized: '{normalized}')")
    CLASS_KEY_CACHE[class_name] = None
    return None

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

def get_disease_info(disease_key):
    """Fetch full disease info + treatments from MySQL."""
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)

        # Disease info
        cur.execute("""
            SELECT d.id, d.disease_key, d.display_name, d.symptoms,
                   d.affected_parts, d.season, d.spread_risk,
                   d.economic_impact, d.is_healthy,
                   p.common_name AS plant_name, p.plant_key,
                   pa.common_name AS pathogen_name,
                   pa.scientific_name AS pathogen_scientific,
                   pa.type AS pathogen_type,
                   pa.spread_mode, pa.favourable_conditions
            FROM diseases d
            JOIN plants p ON d.plant_id = p.id
            LEFT JOIN pathogens pa ON d.pathogen_id = pa.id
            WHERE d.disease_key = %s
        """, (disease_key,))
        disease = cur.fetchone()

        if not disease:
            cur.close(); conn.close()
            return None

        disease_id = disease["id"]

        # Treatments per severity
        cur.execute("""
            SELECT pe.trade_name, pe.chemical_name, pe.pesticide_type,
                   pe.mode_of_action, pe.formulation, pe.is_organic,
                   pe.pre_harvest_interval_days,
                   dpm.treatment_type, dpm.severity_level,
                   dpm.dosage_amount, dpm.dosage_unit,
                   dpm.spray_frequency, dpm.application_method,
                   dpm.application_timing, dpm.protective_gear, dpm.notes
            FROM disease_pesticide_map dpm
            JOIN pesticides pe ON dpm.pesticide_id = pe.id
            WHERE dpm.disease_id = %s
            ORDER BY FIELD(dpm.severity_level,'low','medium','high','critical'),
                     dpm.treatment_type
        """, (disease_id,))
        treatments = cur.fetchall()

        # Organic treatments
        cur.execute("""
            SELECT method_name, method_type, description,
                   preparation, dosage, frequency, effectiveness, notes
            FROM organic_treatments
            WHERE disease_id = %s
        """, (disease_id,))
        organic = cur.fetchall()

        # Severity guide
        cur.execute("""
            SELECT severity_level, visual_cues, affected_area_pct,
                   yield_loss_est, urgency, action
            FROM severity_guide
            WHERE disease_id = %s
            ORDER BY FIELD(severity_level,'low','medium','high','critical')
        """, (disease_id,))
        severity_guide = cur.fetchall()

        cur.close(); conn.close()

        return {
            "disease":        disease,
            "treatments":     treatments,
            "organic":        organic,
            "severity_guide": severity_guide,
        }

    except Exception as e:
        print(f"DB error: {e}")
        traceback.print_exc()
        return None


def log_detection(disease_id, confidence, severity, image_path=None, user_id=None):
    """Log detection to detection_log table."""
    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("""
            INSERT INTO detection_log
                (user_id, image_path, plant_id, disease_id,
                 confidence_pct, severity_level)
            SELECT %s, %s, d.plant_id, %s, %s, %s
            FROM diseases d WHERE d.id = %s
        """, (user_id, image_path, disease_id, confidence, severity, disease_id))
        conn.commit()
        cur.close(); conn.close()
    except Exception as e:
        print(f"Log error: {e}")


#Loading the model
model     = None
processor = None
device    = None

def load_model():
    global model, processor, device
    if not os.path.exists(MODEL_PATH):
        print(f"Model not found at: {MODEL_PATH}")
        return False
    device    = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model     = ViTForImageClassification.from_pretrained(MODEL_PATH)
    processor = ViTImageProcessor.from_pretrained(MODEL_PATH)
    model     = model.to(device)
    model.eval()
    print(f"ViT model loaded | Classes: {model.config.num_labels} | Device: {device}")
    return True

#Prediction 

def run_prediction(pil_image, top_k=5):
    """Run ViT model on PIL image. Returns top_k predictions."""
    img_size  = processor.size["height"]
    transform = Compose([
        Resize(img_size),
        CenterCrop(img_size),
        ToTensor(),
        Normalize(mean=processor.image_mean, std=processor.image_std),
    ])
    tensor = transform(pil_image).unsqueeze(0).to(device)
    with torch.no_grad():
        logits = model(pixel_values=tensor).logits
        probs  = torch.softmax(logits, dim=1)[0]

    top_probs, top_indices = torch.topk(probs, k=min(top_k, model.config.num_labels))
    results = []
    for prob, idx in zip(top_probs, top_indices):
        class_name = model.config.id2label[idx.item()]
        confidence = round(prob.item() * 100, 2)
        results.append({"class": class_name, "confidence": confidence})
    return results


def estimate_severity(confidence):
    """Estimate severity from model confidence as a starting point."""
    if confidence >= 85:
        return "high"
    elif confidence >= 65:
        return "medium"
    elif confidence >= 45:
        return "low"
    else:
        return "low"

#API Routes

@app.route("/api/disease/predict", methods=["POST"])
def predict():
    """
    POST /api/disease/predict
    Body: multipart/form-data with 'image' file
    Optional form field: 'severity' (low/medium/high/critical) — user can override
    Returns: full disease info + treatments
    """
    try:
        if model is None:
            return jsonify({"error": "Model not loaded. Check plant_vit_final folder."}), 500

        # Get image from request
        if "image" not in request.files:
            return jsonify({"error": "No image file provided"}), 400

        file      = request.files["image"]
        img_bytes = file.read()
        pil_image = Image.open(io.BytesIO(img_bytes)).convert("RGB")

        # Run model
        predictions = run_prediction(pil_image, top_k=5)
        if not predictions:
            return jsonify({"error": "Prediction failed"}), 500

        top = predictions[0]
        class_name = top["class"]
        confidence = top["confidence"]

        # Map to disease_key using smart matcher
        print(f"🔍 Predicting: '{class_name}' ({confidence}%)")
        disease_key = label_to_disease_key(class_name)

        # Get severity — user override or estimate from confidence
        user_severity = request.form.get("severity", "").strip().lower()
        severity = user_severity if user_severity in ("low","medium","high","critical") \
                   else estimate_severity(confidence)

        # Fetch disease + treatment info from DB
        db_info = get_disease_info(disease_key) if disease_key else None

        # Log detection
        if db_info:
            user_id = session.get("user_id")
            log_detection(db_info["disease"]["id"], confidence, severity, user_id=user_id)

        # Build response
        response = {
            "success":     True,
            "prediction":  {
                "class_name":   class_name,
                "disease_key":  disease_key,
                "confidence":   confidence,
                "severity":     severity,
            },
            "top5":        predictions,
            "disease":     db_info["disease"]        if db_info else None,
            "treatments":  db_info["treatments"]     if db_info else [],
            "organic":     db_info["organic"]        if db_info else [],
            "severity_guide": db_info["severity_guide"] if db_info else [],
        }

        # If no DB info, return basic response
        if not db_info:
            response["warning"] = f"Disease '{disease_key}' not found in database. Basic prediction only."

        return jsonify(response)

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/disease/classes", methods=["GET"])
def get_classes():
    """Return all supported disease classes."""
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT d.disease_key, d.display_name, d.is_healthy,
                   p.common_name AS plant_name, p.plant_key
            FROM diseases d
            JOIN plants p ON d.plant_id = p.id
            ORDER BY p.common_name, d.display_name
        """)
        classes = cur.fetchall()
        cur.close(); conn.close()
        return jsonify({"classes": classes, "total": len(classes)})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/disease/history", methods=["GET"])
def get_history():
    """Return recent detections."""
    try:
        conn = get_db()
        cur  = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT dl.id, dl.confidence_pct, dl.severity_level,
                   dl.detected_at, dl.city,
                   p.common_name AS plant_name,
                   d.display_name AS disease_name, d.is_healthy
            FROM detection_log dl
            JOIN diseases d ON dl.disease_id = d.id
            JOIN plants   p ON dl.plant_id   = p.id
            ORDER BY dl.detected_at DESC
            LIMIT 20
        """)
        history = cur.fetchall()
        # Convert datetime to string
        for row in history:
            if row.get("detected_at"):
                row["detected_at"] = str(row["detected_at"])
        cur.close(); conn.close()
        return jsonify({"history": history})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

#Main function

if __name__ == "__main__":
    print("\n" + "="*55)
    print(" AgroVeda — Disease Detection API")
    print("="*55)
    if load_model():
        print(" API running on http://127.0.0.1:5001")
        print(" POST /api/disease/predict  — upload image")
        print(" GET  /api/disease/classes  — list diseases")
        print(" GET  /api/disease/history  — recent detections")
        print("="*55 + "\n")
        app.run(debug=False, port=5001, host="127.0.0.1")
    else:
        print("Cannot start — model missing")
        sys.exit(1)
