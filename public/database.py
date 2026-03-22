

import json, os, hashlib
import pymysql
import pymysql.cursors
USE_MYSQL = True
# ══════════════════════════════════════════════
#   EDIT THESE TO MATCH YOUR MYSQL SETUP
# ══════════════════════════════════════════════
DB_CONFIG = {
    "host":     "localhost",
    "port":     3306,
    "user":     "root",
    "password": "root",
    "database": "tn_farmer_db",
    "charset":  "utf8mb4",
}

JSON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tn_schemes.json")


def get_conn():
    return pymysql.connect(**DB_CONFIG, cursorclass=pymysql.cursors.DictCursor, autocommit=False)


def init_db():
    conn = get_conn()
    cur  = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id            INT AUTO_INCREMENT PRIMARY KEY,
            name          VARCHAR(200) NOT NULL,
            email         VARCHAR(200) UNIQUE NOT NULL,
            password_hash VARCHAR(64)  NOT NULL,
            created_at    DATETIME DEFAULT CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4
    """)

    # farmers table — stores full profile when user signs up or updates from home page
    cur.execute("""
        CREATE TABLE IF NOT EXISTS farmers (
            id             INT AUTO_INCREMENT PRIMARY KEY,
            user_id        INT UNIQUE,
            name           VARCHAR(200),
            email          VARCHAR(200) UNIQUE NOT NULL,
            phone          VARCHAR(20),
            age            INT,
            gender         VARCHAR(20),
            caste          VARCHAR(50),
            farmer_type    VARCHAR(100),
            crop           VARCHAR(100),
            annual_income  INT,
            land_ownership VARCHAR(50),
            land_size      FLOAT,
            problem        VARCHAR(100),
            updated_at     DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        ) CHARACTER SET utf8mb4
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS schemes (
            id                 INT AUTO_INCREMENT PRIMARY KEY,
            scheme_name        VARCHAR(500) UNIQUE NOT NULL,
            scheme_type        VARCHAR(10) DEFAULT 'TN',
            description        LONGTEXT,
            benefits           LONGTEXT,
            eligibility        TEXT,
            apply_link         TEXT,
            min_age            INT,
            max_age            INT,
            income_limit       INT,
            caste_categories   TEXT,
            target_gender      TEXT,
            farmer_types       TEXT,
            problems_addressed TEXT,
            search_text        LONGTEXT,
            added_at           DATETIME DEFAULT CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS farmer_queries (
            id             INT AUTO_INCREMENT PRIMARY KEY,
            user_id        INT,
            age            INT,
            gender         VARCHAR(20),
            caste          VARCHAR(50),
            farmer_type    VARCHAR(100),
            problem        VARCHAR(100),
            crop           VARCHAR(100),
            annual_income  INT,
            land_ownership VARCHAR(50),
            land_size      FLOAT,
            result_count   INT,
            searched_at    DATETIME DEFAULT CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS farmer_feedback (
            id          INT AUTO_INCREMENT PRIMARY KEY,
            query_id    INT,
            scheme_name VARCHAR(500),
            rating      INT,
            given_at    DATETIME DEFAULT CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id           INT AUTO_INCREMENT PRIMARY KEY,
            user_id      INT,
            farmer_name  VARCHAR(200),
            farmer_email VARCHAR(200),
            scheme_name  VARCHAR(500),
            match_pct    INT,
            notif_type   VARCHAR(30),   -- 'login','signup','new_scheme'
            status       VARCHAR(20),   -- 'sent','failed'
            sent_at      DATETIME DEFAULT CURRENT_TIMESTAMP
        ) CHARACTER SET utf8mb4
    """)

    conn.commit()
    cur.close()
    conn.close()
    print("✅ MySQL database ready!")


# ─── Schemes ─────────────────────────────────────────────────────────────────
def load_schemes_into_db():
    if not os.path.exists(JSON_PATH):
        print("❌ tn_schemes.json not found! Run build_tn_dataset.py first.")
        return 0
    with open(JSON_PATH, encoding="utf-8") as f:
        schemes = json.load(f)
    conn  = get_conn()
    cur   = conn.cursor()
    count = 0
    for s in schemes:
        try:
            cur.execute("""
                INSERT INTO schemes
                    (scheme_name,scheme_type,description,benefits,eligibility,
                     apply_link,min_age,max_age,income_limit,
                     caste_categories,target_gender,farmer_types,problems_addressed,search_text)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON DUPLICATE KEY UPDATE
                    description=VALUES(description), benefits=VALUES(benefits),
                    eligibility=VALUES(eligibility), apply_link=VALUES(apply_link),
                    caste_categories=VALUES(caste_categories),
                    target_gender=VALUES(target_gender),
                    farmer_types=VALUES(farmer_types),
                    problems_addressed=VALUES(problems_addressed),
                    search_text=VALUES(search_text)
            """, (
                s["scheme_name"], s.get("scheme_type","TN"),
                s.get("description",""), s.get("benefits",""),
                s.get("eligibility",""), s.get("apply_link",""),
                s.get("min_age"), s.get("max_age"), s.get("income_limit"),
                json.dumps(s.get("caste_categories",[])),
                json.dumps(s.get("target_gender",[])),
                json.dumps(s.get("farmer_types",[])),
                json.dumps(s.get("problems_addressed",[])),
                s.get("search_text",""),
            ))
            count += 1
        except Exception as e:
            print(f"  Skip: {s.get('scheme_name','?')[:40]} — {e}")
    conn.commit()
    cur.close()
    conn.close()
    print(f"✅ {count} schemes loaded into MySQL.")
    return count


def get_all_schemes():
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM schemes ORDER BY id")
    rows = cur.fetchall()
    cur.close(); conn.close()
    result = []
    for r in rows:
        d = dict(r)
        for field in ["caste_categories","target_gender","farmer_types","problems_addressed"]:
            try:    d[field] = json.loads(d[field]) if d[field] else []
            except: d[field] = []
        result.append(d)
    return result


# ─── Users ───────────────────────────────────────────────────────────────────
def hash_pw(pw):
    return hashlib.sha256(pw.encode()).hexdigest()

def create_user(name, email, password):
    """Create user + farmer row. Returns user dict or None if email exists."""
    conn = get_conn()
    cur  = conn.cursor()
    try:
        cur.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (%s,%s,%s)",
            (name, email, hash_pw(password))
        )
        uid = cur.lastrowid
        # Create farmer row with name+email pre-filled
        cur.execute(
            "INSERT INTO farmers (user_id, name, email) VALUES (%s,%s,%s)",
            (uid, name, email)
        )
        conn.commit()
        return {"id": uid, "name": name, "email": email}
    except pymysql.IntegrityError:
        conn.rollback()
        return None
    finally:
        cur.close(); conn.close()

def get_user_by_email_password(email, password):
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM users WHERE email=%s AND password_hash=%s",
                (email, hash_pw(password)))
    row = cur.fetchone()
    cur.close(); conn.close()
    return dict(row) if row else None

def email_exists(email):
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("SELECT id FROM users WHERE email=%s", (email,))
    r = cur.fetchone()
    cur.close(); conn.close()
    return r is not None


# ─── Farmer Profile (upsert from home page) ──────────────────────────────────
def upsert_farmer(user_id, email, data):
    """Save/update farmer profile from home page form submission."""
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO farmers (user_id, email, name, phone, age, gender, caste,
            farmer_type, crop, annual_income, land_ownership, land_size, problem)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON DUPLICATE KEY UPDATE
            age=VALUES(age), gender=VALUES(gender), caste=VALUES(caste),
            farmer_type=VALUES(farmer_type), crop=VALUES(crop),
            annual_income=VALUES(annual_income), land_ownership=VALUES(land_ownership),
            land_size=VALUES(land_size), problem=VALUES(problem),
            phone=VALUES(phone)
    """, (
        user_id, email,
        data.get("name",""), data.get("phone",""),
        data.get("age"), data.get("gender",""), data.get("caste",""),
        data.get("farmer_type",""), data.get("crop",""),
        data.get("annual_income"), data.get("land_ownership",""),
        data.get("land_size"), data.get("problem",""),
    ))
    conn.commit()
    cur.close(); conn.close()

def get_farmer_by_user_id(user_id):
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM farmers WHERE user_id=%s", (user_id,))
    row = cur.fetchone()
    cur.close(); conn.close()
    return dict(row) if row else None

def get_all_farmers():
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("SELECT * FROM farmers ORDER BY id DESC")
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [dict(r) for r in rows]


# ─── Queries & Feedback ──────────────────────────────────────────────────────
def save_query(farmer, results, user_id=None):
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO farmer_queries
            (user_id,age,gender,caste,farmer_type,problem,crop,annual_income,land_ownership,land_size,result_count)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    """, (
        user_id, farmer.get("age"), farmer.get("gender",""),
        farmer.get("caste",""), farmer.get("farmer_type",""),
        farmer.get("problem",""), farmer.get("crop",""),
        farmer.get("annual_income"), farmer.get("land_ownership",""),
        farmer.get("land_size"), len(results),
    ))
    qid = cur.lastrowid
    conn.commit(); cur.close(); conn.close()
    return qid

def save_feedback(query_id, scheme_name, rating):
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("INSERT INTO farmer_feedback (query_id,scheme_name,rating) VALUES (%s,%s,%s)",
                (query_id, scheme_name, rating))
    conn.commit(); cur.close(); conn.close()

def log_notification(user_id, name, email, scheme_name, match_pct, notif_type, status):
    conn = get_conn()
    cur  = conn.cursor()
    cur.execute("""
        INSERT INTO notifications (user_id,farmer_name,farmer_email,scheme_name,match_pct,notif_type,status)
        VALUES (%s,%s,%s,%s,%s,%s,%s)
    """, (user_id, name, email, scheme_name, match_pct, notif_type, status))
    conn.commit(); cur.close(); conn.close()


# ─── Stats ───────────────────────────────────────────────────────────────────
def get_stats():
    import datetime
    conn = get_conn()
    cur  = conn.cursor()
    def scalar(sql):
        cur.execute(sql); r = cur.fetchone(); return list(r.values())[0] if r else 0
    def rows(sql):
        cur.execute(sql); return cur.fetchall()

    s = {}
    s["total_searches"]     = scalar("SELECT COUNT(*) cnt FROM farmer_queries")
    s["total_feedback"]     = scalar("SELECT COUNT(*) cnt FROM farmer_feedback")
    s["helpful_count"]      = scalar("SELECT COUNT(*) cnt FROM farmer_feedback WHERE rating=1")
    s["registered_farmers"] = scalar("SELECT COUNT(*) cnt FROM farmers")
    s["total_schemes"]      = scalar("SELECT COUNT(*) cnt FROM schemes")
    s["emails_sent"]        = scalar("SELECT COUNT(*) cnt FROM notifications WHERE status='sent'")
    s["top_problems"]       = list(rows("""SELECT problem, COUNT(*) as count FROM farmer_queries
        WHERE problem!='' GROUP BY problem ORDER BY count DESC LIMIT 6"""))
    s["top_schemes"]        = list(rows("""SELECT scheme_name, COUNT(*) as cnt FROM farmer_feedback
        GROUP BY scheme_name ORDER BY cnt DESC LIMIT 5"""))
    s["recent_searches"]    = list(rows("""SELECT age,gender,caste,farmer_type,problem,result_count,searched_at
        FROM farmer_queries ORDER BY id DESC LIMIT 10"""))
    s["notifications_list"] = list(rows("""SELECT farmer_name,farmer_email,scheme_name,match_pct,notif_type,status,sent_at
        FROM notifications ORDER BY id DESC LIMIT 15"""))
    s["farmers_list"]       = list(rows("""SELECT f.name,f.email,f.farmer_type,f.caste,
        f.land_ownership,f.problem,f.updated_at FROM farmers f ORDER BY f.id DESC LIMIT 20"""))
    cur.close(); conn.close()

    def serial(obj):
        if isinstance(obj, datetime.datetime): return str(obj)
        return obj
    for key in ["recent_searches","notifications_list","farmers_list","top_problems","top_schemes"]:
        s[key] = [{k: serial(v) for k,v in row.items()} for row in (s.get(key) or [])]
    return s


if __name__ == "__main__":
    init_db()
    load_schemes_into_db()
