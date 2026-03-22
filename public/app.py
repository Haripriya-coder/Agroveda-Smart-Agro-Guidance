"""
app.py — AgroVeda · Smart Farming Platform
============================================
Changes in this version:
  - Admin credentials hardcoded (ADMIN_USERNAME / ADMIN_PASSWORD)
  - /api/admin-login   → validates admin, sets session role='admin'
  - /api/auth-status   → returns {logged_in, name, role} for frontend auth guard
  - /admin             → only accessible when session role='admin'
  - /api/login         → sets role='farmer'
  - /api/signup        → sets role='farmer'
  - /login?next=<path> → redirect-back after login

Run: python app.py
"""

from flask import Flask, request, jsonify, render_template, session, redirect
import smtplib, traceback, datetime, json
from email.mime.multipart import MIMEMultipart
from email.mime.text      import MIMEText
from database import (init_db, load_schemes_into_db, save_query, save_feedback,
                      get_stats, upsert_farmer, get_all_farmers,
                      log_notification, create_user, get_user_by_email_password,
                      email_exists, get_farmer_by_user_id)
from ml_engine import get_matcher

app = Flask(__name__)
app.secret_key = "tn_farmer_secret_2024_v2"

init_db()
load_schemes_into_db()
ML = get_matcher()

# ══════════════════════════════════════════════════════════
#  EMAIL CONFIG
# ══════════════════════════════════════════════════════════
EMAIL_SENDER   = "agroveda123@gmail.com"
EMAIL_PASSWORD = "fdfb npmb vdex mpzc"

# ══════════════════════════════════════════════════════════
#  ADMIN CREDENTIALS — change these to your own
# ══════════════════════════════════════════════════════════
ADMIN_USERNAME = "agroveda_admin"
ADMIN_PASSWORD = "AgroVeda@2024!"
# ══════════════════════════════════════════════════════════


# ─── Email helper ─────────────────────────────────────────
def _send(to_email, subject, html_body):
    try:
        msg            = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"]    = EMAIL_SENDER
        msg["To"]      = to_email
        msg.attach(MIMEText(html_body, "html"))
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
            s.login(EMAIL_SENDER, EMAIL_PASSWORD)
            s.sendmail(EMAIL_SENDER, to_email, msg.as_string())
        print(f"  ✅ Email sent → {to_email}")
        return True
    except Exception as e:
        print(f"  ❌ Email failed → {to_email}: {e}")
        return False


def send_signup_email(name, email):
    html = f"""<html><body style="font-family:'Segoe UI',sans-serif;background:#f5f0e8;margin:0;padding:0">
    <table width="100%"><tr><td align="center" style="padding:32px 16px">
    <table width="560" style="background:white;border-radius:16px;overflow:hidden;box-shadow:0 8px 32px rgba(0,0,0,.1)">
      <tr><td style="background:linear-gradient(135deg,#1a3d0a,#4a8c22);padding:28px 32px">
        <h2 style="color:white;margin:0;font-size:1.3rem">🌿 AgroVeda — Smart Farming Platform</h2>
        <p style="color:rgba(255,255,255,.7);margin:5px 0 0;font-size:.85rem">Welcome to the family!</p>
      </td></tr>
      <tr><td style="padding:28px 32px">
        <p style="font-size:1.05rem;color:#1a3d0a">Vanakkam <strong>{name}</strong>! 🙏</p>
        <p style="color:#555;line-height:1.75;margin:12px 0">Welcome to <strong>AgroVeda</strong> — your all-in-one smart farming companion.</p>
        <div style="background:#f0f7e6;border-left:4px solid #4a8c22;padding:16px 18px;border-radius:8px;margin:20px 0">
          <strong style="color:#1a3d0a">Here's what AgroVeda offers you:</strong>
          <ul style="color:#3d5c1a;margin:8px 0 0 16px;line-height:2.1;font-size:.9rem">
            <li>🌿 <strong>Plant Disease Detection</strong> — Upload a photo, get instant diagnosis</li>
            <li>📋 <strong>Plant Care Guidelines</strong></li>
            <li>🌤️ <strong>Smart Crop Advisor</strong></li>
            <li>🏛️ <strong>Government Scheme Recommendations</strong></li>
          </ul>
        </div>
        <p style="color:#aaa;font-size:.78rem;border-top:1px solid #eee;padding-top:14px;text-align:center">
          AgroVeda · Smart Farming Platform · Tamil Nadu, India
        </p>
      </td></tr>
    </table></td></tr></table></body></html>"""
    return _send(email, "🌿 Welcome to AgroVeda — Your Smart Farming Companion!", html)


def send_login_email(name, email):
    time_str = datetime.datetime.now().strftime("%d %b %Y, %I:%M %p")
    html = f"""<html><body style="font-family:'Segoe UI',sans-serif;background:#f5f0e8;margin:0;padding:0">
    <table width="100%"><tr><td align="center" style="padding:32px 16px">
    <table width="560" style="background:white;border-radius:16px;overflow:hidden">
      <tr><td style="background:linear-gradient(135deg,#1a3d0a,#4a8c22);padding:28px 32px">
        <h2 style="color:white;margin:0;font-size:1.3rem">🌿 AgroVeda — Login Notification</h2>
      </td></tr>
      <tr><td style="padding:28px 32px">
        <p style="font-size:1.05rem;color:#1a3d0a">Vanakkam <strong>{name}</strong>! 👋</p>
        <p style="color:#555;line-height:1.75">You successfully logged into AgroVeda at <strong>{time_str}</strong>.</p>
        <ul style="color:#3d5c1a;margin:8px 0 0 16px;line-height:2.1;font-size:.9rem">
            <li>🌿 <strong>Plant Disease Detection</strong> — Upload a photo, get instant diagnosis</li>
            <li>📋 <strong>Plant Care Guidelines</strong></li>
            <li>🌤️ <strong>Smart Crop Advisor</strong></li>
            <li>🏛️ <strong>Government Scheme Recommendations</strong></li>
          </ul>
        <p style="color:#777;font-size:.85rem">If this was not you, please change your password immediately.</p>
        <p style="color:#aaa;font-size:.78rem;border-top:1px solid #eee;padding-top:14px;text-align:center;margin-top:20px">
          AgroVeda · Smart Farming Platform · Tamil Nadu, India
        </p>
      </td></tr>
    </table></td></tr></table></body></html>"""
    return _send(email, "🔐 Successful Login — AgroVeda", html)


def send_scheme_alert_email(name, email, scheme_name, match_pct, benefits):
    short = (benefits[:220]+"...") if len(benefits) > 220 else benefits
    html = f"""<html><body style="font-family:'Segoe UI',sans-serif;background:#f5f0e8;margin:0;padding:0">
    <table width="100%"><tr><td align="center" style="padding:32px 16px">
    <table width="560" style="background:white;border-radius:16px;overflow:hidden">
      <tr><td style="background:linear-gradient(135deg,#1a3d0a,#4a8c22);padding:28px 32px">
        <h2 style="color:white;margin:0;font-size:1.3rem">🌿 AgroVeda — New Scheme Alert!</h2>
      </td></tr>
      <tr><td style="padding:28px 32px">
        <p style="font-size:1.05rem;color:#1a3d0a">Vanakkam <strong>{name}</strong>! 🌾</p>
        <div style="background:#f0f7e6;border-left:4px solid #4a8c22;padding:18px;border-radius:8px;margin:20px 0">
          <strong style="color:#1a3d0a;font-size:1.05rem">{scheme_name}</strong><br>
          <span style="background:#dcfce7;color:#166534;padding:4px 13px;border-radius:20px;font-size:.82rem;font-weight:700;display:inline-block;margin:10px 0">✅ {match_pct}% Match</span>
          <p style="color:#444;font-size:.88rem;line-height:1.65;margin:6px 0 0"><strong>Benefits:</strong> {short}</p>
        </div>
        <p style="color:#aaa;font-size:.78rem;border-top:1px solid #eee;padding-top:14px;text-align:center">
          AgroVeda · Smart Farming Platform · Tamil Nadu, India
        </p>
      </td></tr>
    </table></td></tr></table></body></html>"""
    return _send(email, f"🏛️ New Scheme Alert — {scheme_name} | AgroVeda", html)


# ════════════════════════════════════════════════════════════════
# AUTH STATUS — called by agroveda-auth.js on every page
# ════════════════════════════════════════════════════════════════

@app.route("/api/auth-status")
def api_auth_status():
    """Returns current session info for frontend auth guard."""
    if session.get("user"):
        return jsonify({
            "logged_in": True,
            "name":      session.get("user"),
            "email":     session.get("email",""),
            "role":      session.get("role", "farmer"),
        })
    return jsonify({"logged_in": False})


# ════════════════════════════════════════════════════════════════
# PAGE ROUTES
# ════════════════════════════════════════════════════════════════

@app.route("/login")
def login_page():
    if session.get("user"):
        role = session.get("role","farmer")
        return redirect("/admin" if role == "admin" else "/schemes")
    return render_template("login.html")

@app.route("/schemes")
def schemes_page():
    if not session.get("user"):
        return redirect("/login?next=/schemes")
    return render_template("schemes.html", user=session.get("user","Farmer"))

@app.route("/admin")
def admin_page():
    # Only admin role can access
    if session.get("role") != "admin":
        return redirect("/login?next=/admin")
    return render_template("admin.html")

@app.route("/register")
def register_page():
    return redirect("/login")

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')



# AUTH APIs


@app.route("/api/admin-login", methods=["POST"])
def api_admin_login():
    """Admin-only login — hardcoded credentials."""
    d    = request.get_json(force=True) or {}
    user = d.get("username","").strip()
    pw   = d.get("password","")
    if user == ADMIN_USERNAME and pw == ADMIN_PASSWORD:
        session["user"]  = "Admin"
        session["role"]  = "admin"
        session["email"] = EMAIL_SENDER
        print(f"  ✅ Admin login successful")
        return jsonify({"success": True})
    print(f"  ❌ Admin login failed — wrong credentials")
    return jsonify({"success": False, "error": "Invalid admin credentials"})


@app.route("/api/signup", methods=["POST"])
def api_signup():
    d     = request.get_json(force=True)
    name  = d.get("name","").strip()
    email = d.get("email","").strip().lower()
    pw    = d.get("password","")
    if not name or not email or not pw:
        return jsonify({"success":False,"error":"All fields required"})
    if email_exists(email):
        return jsonify({"success":False,"error":"Email already registered!"})
    user = create_user(name, email, pw)
    if not user:
        return jsonify({"success":False,"error":"Registration failed. Try again."})
    session["user"]    = name
    session["email"]   = email
    session["user_id"] = user["id"]
    session["role"]    = "farmer"
    ok = send_signup_email(name, email)
    log_notification(user["id"], name, email, "Account Created", 100, "signup",
                     "sent" if ok else "failed")
    return jsonify({"success":True})


@app.route("/api/login", methods=["POST"])
def api_login():
    d     = request.get_json(force=True)
    email = d.get("email","").strip().lower()
    pw    = d.get("password","")
    user  = get_user_by_email_password(email, pw)
    if not user:
        return jsonify({"success":False,"error":"Invalid email or password!"})
    session["user"]    = user["name"]
    session["email"]   = email
    session["user_id"] = user["id"]
    session["role"]    = "farmer"
    ok = send_login_email(user["name"], email)
    log_notification(user["id"], user["name"], email, "Login", 100, "login",
                     "sent" if ok else "failed")
    return jsonify({"success":True})


from flask import Flask, jsonify, render_template, session
import json, os

COUNTER_FILE = 'visitor_count.json'

def get_count():
    if os.path.exists(COUNTER_FILE):
        with open(COUNTER_FILE, 'r') as f:
            return json.load(f).get('count', 0)
    return 0

def increment_count():
    count = get_count() + 1
    with open(COUNTER_FILE, 'w') as f:
        json.dump({'count': count}, f)
    return count

# ✅ API route to get/increment visitor count
@app.route('/visitor-count')
def visitor_count():
    # Only count once per browser session
    if 'visited' not in session:
        session['visited'] = True
        count = increment_count()
    else:
        count = get_count()
    return jsonify({'count': count})
# ════════════════════════════════════════════════════════════════
# MATCH API
# ════════════════════════════════════════════════════════════════

@app.route("/api/match", methods=["POST"])
def api_match():
    try:
        farmer  = request.get_json(force=True)
        results = ML.match(farmer, top_n=10)
        user_id = session.get("user_id")
        email   = session.get("email","")
        name    = session.get("user","")
        if user_id:
            farmer["name"]  = name
            farmer["email"] = email
            upsert_farmer(user_id, email, farmer)
        qid = save_query(farmer, results, user_id)
        return jsonify({"results": results, "query_id": qid})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


# ════════════════════════════════════════════════════════════════
# FEEDBACK
# ════════════════════════════════════════════════════════════════

@app.route("/api/feedback", methods=["POST"])
def api_feedback():
    try:
        d = request.get_json(force=True)
        save_feedback(d["query_id"], d["scheme_name"], d["rating"])
        ML.retrain()
        return jsonify({"status":"saved"})
    except Exception as e:
        return jsonify({"error":str(e)}), 500


# ════════════════════════════════════════════════════════════════
# NOTIFY
# ════════════════════════════════════════════════════════════════

@app.route("/api/notify", methods=["POST"])
def api_notify():
    try:
        scheme_name = (request.get_json(force=True) or {}).get("scheme_name","").strip()
        if not scheme_name:
            return jsonify({"error":"Enter scheme name"}), 400
        scheme_obj = next((s for s in ML.schemes
                           if scheme_name.lower() in s["scheme_name"].lower()), None)
        if not scheme_obj:
            return jsonify({"error":f"Scheme '{scheme_name}' not found."}), 404
        farmers = get_all_farmers()
        sent = not_eligible = failed = 0
        for f in farmers:
            if not f.get("email"): continue
            results = ML.match(f, top_n=45)
            match   = next((r for r in results
                            if scheme_name.lower() in r["scheme_name"].lower()), None)
            if not match or not match["eligible"]:
                not_eligible += 1
                log_notification(f.get("user_id"), f.get("name",""), f["email"],
                                 scheme_obj["scheme_name"],
                                 match["match_percent"] if match else 0,
                                 "new_scheme", "not_eligible")
                continue
            ok = send_scheme_alert_email(
                f.get("name","Farmer"), f["email"],
                scheme_obj["scheme_name"], match["match_percent"],
                scheme_obj.get("benefits",""))
            status = "sent" if ok else "failed"
            log_notification(f.get("user_id"), f.get("name",""), f["email"],
                             scheme_obj["scheme_name"], match["match_percent"],
                             "new_scheme", status)
            if ok: sent   += 1
            else:  failed += 1
        return jsonify({"sent":sent,"not_eligible":not_eligible,
                        "failed":failed,"total_checked":len(farmers)})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error":str(e)}), 500


# ════════════════════════════════════════════════════════════════
# ADD SCHEME
# ════════════════════════════════════════════════════════════════

def _check_farmer_eligibility(farmer, scheme):
    def to_list(val):
        if not val: return []
        if isinstance(val, list): return [str(v).strip().lower() for v in val]
        try:
            parsed = json.loads(val)
            if isinstance(parsed, list): return [str(v).strip().lower() for v in parsed]
        except: pass
        return [v.strip().lower() for v in str(val).split(",") if v.strip()]
    try:
        age    = int(farmer.get("age") or 0)
        income = int(farmer.get("annual_income") or 0)
        gender = str(farmer.get("gender") or "").strip().lower()
        caste  = str(farmer.get("caste") or "").strip().lower()
        ftype  = str(farmer.get("farmer_type") or "").strip().lower()
        s_min_age   = int(scheme.get("min_age") or 0)
        s_max_age   = int(scheme.get("max_age") or 120)
        s_inc_limit = int(scheme.get("income_limit") or 0)
        s_genders = to_list(scheme.get("target_gender"))
        s_castes  = to_list(scheme.get("caste_categories"))
        s_ftypes  = to_list(scheme.get("farmer_types"))
        def unrestricted(lst):
            return not lst or any(v in lst for v in ("all","any",""))
        if age and s_min_age and age < s_min_age: return False
        if age and s_max_age and age > s_max_age: return False
        if income and s_inc_limit and income > s_inc_limit: return False
        if gender and not unrestricted(s_genders):
            if gender not in s_genders: return False
        if caste and not unrestricted(s_castes):
            if caste not in s_castes: return False
        if ftype and not unrestricted(s_ftypes):
            if ftype not in s_ftypes: return False
        return True
    except: return True


def _save_scheme_to_db(scheme):
    from database import get_conn
    search_text = " ".join(filter(None,[
        scheme.get("scheme_name",""), scheme.get("description",""),
        scheme.get("benefits",""), scheme.get("eligibility",""),
        scheme.get("problems_addressed",""),
    ]))
    def to_json_list(val):
        if not val: return json.dumps([])
        if isinstance(val, list): return json.dumps(val)
        return json.dumps([v.strip() for v in str(val).split(",") if v.strip()])
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO schemes
            (scheme_name,scheme_type,description,benefits,eligibility,
             apply_link,min_age,max_age,income_limit,
             caste_categories,target_gender,farmer_types,
             problems_addressed,search_text)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        scheme.get("scheme_name",""), "TN",
        scheme.get("description",""), scheme.get("benefits",""),
        scheme.get("eligibility", scheme.get("problems_addressed","")),
        scheme.get("apply_link","https://www.myscheme.gov.in"),
        int(scheme.get("min_age") or 0) or None,
        int(scheme.get("max_age") or 0) or None,
        int(scheme.get("income_limit") or 0) or None,
        to_json_list(scheme.get("caste_categories","")),
        to_json_list(scheme.get("target_gender","")),
        to_json_list(scheme.get("farmer_types","")),
        scheme.get("problems_addressed",""), search_text,
    ))
    conn.commit()
    new_id = cur.lastrowid
    cur.close(); conn.close()
    return new_id


@app.route("/api/add_scheme", methods=["POST"])
def api_add_scheme():
    try:
        scheme = request.get_json(force=True) or {}
        if not scheme.get("scheme_name","").strip():
            return jsonify({"success":False,"error":"Scheme name is required."}), 400
        new_id = _save_scheme_to_db(scheme)
        scheme["id"] = new_id
        try:
            load_schemes_into_db()
            if hasattr(ML,"reload"): ML.reload()
        except: pass
        farmers = get_all_farmers()
        sent = not_eligible = failed = 0
        eligible_list = []
        for f in farmers:
            if not f.get("email"): continue
            is_eligible = _check_farmer_eligibility(f, scheme)
            match_pct = 0
            try:
                results  = ML.match(f, top_n=50)
                ml_match = next((r for r in results
                    if scheme["scheme_name"].lower() in r["scheme_name"].lower()), None)
                if ml_match:
                    match_pct   = ml_match.get("match_percent",0)
                    is_eligible = is_eligible or ml_match.get("eligible",False)
            except: pass
            if not is_eligible:
                not_eligible += 1
                log_notification(f.get("user_id"),f.get("name",""),f["email"],
                                 scheme["scheme_name"],match_pct,"new_scheme","not_eligible")
                continue
            eff_pct = match_pct if match_pct else 80
            ok = send_scheme_alert_email(f.get("name","Farmer"),f["email"],
                                         scheme["scheme_name"],eff_pct,scheme.get("benefits",""))
            status = "sent" if ok else "failed"
            log_notification(f.get("user_id"),f.get("name",""),f["email"],
                             scheme["scheme_name"],eff_pct,"new_scheme",status)
            eligible_list.append({"name":f.get("name",""),"email":f["email"],"match":eff_pct,"status":status})
            if ok: sent   += 1
            else:  failed += 1
        return jsonify({"success":True,"scheme_id":new_id,"scheme_name":scheme["scheme_name"],
                        "total_farmers":len(farmers),"eligible":sent+failed,
                        "not_eligible":not_eligible,"emails_sent":sent,
                        "emails_failed":failed,"eligible_list":eligible_list})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"success":False,"error":str(e)}), 500


@app.route("/api/stats")
def api_stats():
    try:
        return jsonify(get_stats())
    except Exception as e:
        return jsonify({"error":str(e)}), 500


if __name__ == "__main__":
    print("\n" + "="*58)
    print("  🌿  AgroVeda — Smart Farming Platform")
    print("="*58)
    print(f"  🔑  Admin user : {ADMIN_USERNAME}")
    print(f"  🔑  Admin pass : {ADMIN_PASSWORD}")
    print("="*58)
    app.run(debug=False, port=5000)
