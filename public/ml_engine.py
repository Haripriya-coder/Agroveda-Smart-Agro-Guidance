
import json, os, numpy as np, sqlite3
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.linear_model import LogisticRegression

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class SchemeVectorizer:
    def __init__(self):
        self.vec = TfidfVectorizer(max_features=3000, ngram_range=(1,2),
                                   stop_words="english", sublinear_tf=True, min_df=1)
        self.matrix = None
        self.schemes = []

    def fit(self, schemes):
        self.schemes = schemes
        texts = []
        for s in schemes:
            t = " ".join([
                (s.get("scheme_name","") + " ") * 4,
                (s.get("eligibility","") + " ") * 3,
                (s.get("benefits","")   + " ") * 2,
                s.get("description",""),
                (" ".join(s.get("farmer_types",[])) + " ") * 3,
                (" ".join(s.get("problems_addressed",[])) + " ") * 3,
                (" ".join(s.get("caste_categories",[])) + " ") * 2,
            ])
            texts.append(t.lower())
        self.matrix = self.vec.fit_transform(texts)

    def query(self, farmer):
        parts = []
        if farmer.get("farmer_type"): parts.append((farmer["farmer_type"] + " ") * 3)
        if farmer.get("problem"):     parts.append((farmer["problem"] + " ") * 3)
        if farmer.get("crop"):        parts.append((farmer["crop"] + " ") * 2)
        if farmer.get("caste") not in ("", "General", None): parts.append(farmer["caste"])
        if farmer.get("gender") == "Female": parts.append("women female farmer")
        if farmer.get("land_ownership") == "leased": parts.append("tenant lease farmer")
        if farmer.get("land_size") and float(farmer["land_size"]) <= 2.5:
            parts.append("small marginal farmer")
        q = " ".join(parts).lower() or "farmer scheme Tamil Nadu"
        return cosine_similarity(self.vec.transform([q]), self.matrix)[0]


def smart_filter(farmer, scheme):
    bonus, penalty, reasons = 0.0, 0.0, []
    fc = farmer.get("caste") or "General"
    sc = scheme.get("caste_categories") or ["All"]
    if isinstance(sc, str):
        try: sc = json.loads(sc)
        except: sc = ["All"]
    if "All" in sc: bonus += 1
    elif fc in sc: bonus += 3; reasons.append(f"Caste match ({fc})")
    else: penalty += 2

    fg = farmer.get("gender") or "Both"
    sg = scheme.get("target_gender") or ["Both"]
    if isinstance(sg, str):
        try: sg = json.loads(sg)
        except: sg = ["Both"]
    if "Both" in sg: bonus += 0.5
    elif fg in sg: bonus += 1.5; reasons.append(f"{fg} farmer eligible")
    else: penalty += 2

    prob = farmer.get("problem") or ""
    sp = scheme.get("problems_addressed") or []
    if isinstance(sp, str):
        try: sp = json.loads(sp)
        except: sp = []
    if prob and prob in sp: bonus += 4; reasons.append(f"Directly addresses: {prob}")

    ft = farmer.get("farmer_type") or ""
    st = scheme.get("farmer_types") or []
    if isinstance(st, str):
        try: st = json.loads(st)
        except: st = []
    if ft and ft in st: bonus += 2; reasons.append(f"Matches your farming: {ft}")
    elif "General Farmer" in st: bonus += 0.3

    land_size = farmer.get("land_size")
    try: land_size = float(land_size) if land_size else None
    except: land_size = None
    if land_size and land_size <= 2.5 and "Small/Marginal Farmer" in st:
        bonus += 2; reasons.append("Small/marginal benefit (≤2.5 acres)")

    land_own = farmer.get("land_ownership") or ""
    stext = ((scheme.get("eligibility") or "") + " " + (scheme.get("description") or "")).lower()
    if land_own == "leased" and ("tenant" in stext or "lease" in stext):
        bonus += 1.5; reasons.append("Available for tenant farmers")
    elif land_own == "owned" and ("patta" in stext or "own land" in stext):
        bonus += 1; reasons.append("Suitable for land owners")

    inc = farmer.get("annual_income")
    ilim = scheme.get("income_limit")
    try: inc = int(inc) if inc else None
    except: inc = None
    try: ilim = int(ilim) if ilim else None
    except: ilim = None
    if inc and ilim:
        if inc <= ilim: bonus += 1; reasons.append("Within income limit")
        else: penalty += 1.5; reasons.append("⚠️ Income may exceed limit")

    age = farmer.get("age")
    try: age = int(age) if age else None
    except: age = None
    if age:
        mn = scheme.get("min_age"); mx = scheme.get("max_age")
        try: mn = int(mn) if mn else None
        except: mn = None
        try: mx = int(mx) if mx else None
        except: mx = None
        if mn and age < mn: penalty += 2; reasons.append(f"⚠️ Min age is {mn}")
        elif mx and age > mx: penalty += 2; reasons.append(f"⚠️ Max age is {mx}")
        elif mn or mx: bonus += 0.5; reasons.append("Age is eligible")

    return bonus, penalty, reasons


CASTES   = ["General","SC","ST","OBC","Minority"]
FTYPES   = ["General Farmer","Small/Marginal Farmer","Animal Husbandry",
            "Horticulture","Fisheries","Organic Farming","Sericulture"]
PROBLEMS = ["","Loan/Credit","Subsidy","Insurance","Training",
            "Equipment/Tools","Seeds/Inputs","Water/Irrigation",
            "Marketing","Pension","Scholarship"]
GENDERS  = ["","Male","Female"]
LAND_OWN = ["","owned","leased","both"]

def encode(farmer):
    def si(lst, v):
        try: return lst.index(str(v)) / max(len(lst)-1,1)
        except: return 0.0
    return np.array([
        si(GENDERS,  farmer.get("gender","")),
        si(CASTES,   farmer.get("caste","General")),
        si(FTYPES,   farmer.get("farmer_type","")),
        si(PROBLEMS, farmer.get("problem","")),
        si(LAND_OWN, farmer.get("land_ownership","")),
        min((farmer.get("annual_income") or 0) / 500000.0, 1.0),
        min(float(farmer.get("land_size") or 0) / 20.0, 1.0),
        (farmer.get("age") or 35) / 100.0,
    ])


class FeedbackReRanker:
    MIN = 10
    def __init__(self):
        self.model = LogisticRegression(max_iter=500, random_state=42)
        self.is_trained = False

    def load_feedback(self):
        from database import get_conn, USE_MYSQL
        try:
            conn = get_conn()
            if USE_MYSQL:
                cur = conn.cursor()
                cur.execute("""SELECT fq.age, fq.gender, fq.caste, fq.farmer_type,
                   fq.problem, fq.land_ownership, fq.land_size,
                   fq.annual_income, ff.rating
                   FROM farmer_feedback ff JOIN farmer_queries fq ON ff.query_id = fq.id""")
                rows = cur.fetchall()
                cur.close()
            else:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("""SELECT fq.age, fq.gender, fq.caste, fq.farmer_type,
                   fq.problem, fq.land_ownership, fq.land_size,
                   fq.annual_income, ff.rating
                   FROM farmer_feedback ff JOIN farmer_queries fq ON ff.query_id = fq.id""").fetchall()
            conn.close()
            X, y = [], []
            for row in rows:
                d = dict(row); rating = d.pop("rating")
                X.append(encode(d)); y.append(rating)
            return X, y
        except: return [], []

    def train(self):
        X, y = self.load_feedback()
        if len(X) < self.MIN or len(set(y)) < 2:
            self.is_trained = False; return False
        self.model.fit(np.array(X), np.array(y))
        self.is_trained = True
        return True

    def predict(self, farmer):
        if not self.is_trained: return 0.5
        return float(self.model.predict_proba(encode(farmer).reshape(1,-1))[0][1])


class MLMatcher:
    def __init__(self):
        self.vectorizer = SchemeVectorizer()
        self.reranker   = FeedbackReRanker()
        self.schemes    = []

    def build(self, schemes):
        self.schemes = schemes
        self.vectorizer.fit(schemes)
        self.reranker.train()
        print(f"✅ ML Matcher ready! ({len(schemes)} TN schemes)")
        return self

    def retrain(self): return self.reranker.train()

    def match(self, farmer, top_n=10):
        sims = self.vectorizer.query(farmer)
        fb   = self.reranker.predict(farmer)
        results = []
        for i, scheme in enumerate(self.schemes):
            bonus, penalty, reasons = smart_filter(farmer, scheme)
            tfidf_norm  = float(sims[i]) * 10
            filter_norm = max(0.0, bonus - penalty)
            final = tfidf_norm * 0.50 + filter_norm * 0.30 + fb * 2.0 * 0.20
            tfidf_pct  = float(sims[i]) * 100
            filter_pct = min(100.0, (filter_norm / 10.0) * 100)
            match_pct  = min(100, int(tfidf_pct * 0.5 + filter_pct * 0.5))
            eligible   = match_pct >= 45 and not any("⚠️" in r for r in reasons)
            results.append({
                "scheme_name":   scheme.get("scheme_name",""),
                "description":   (scheme.get("description") or "").strip(),
                "benefits":      (scheme.get("benefits") or "").strip(),
                "eligibility":   (scheme.get("eligibility") or "").strip(),
                "apply_link":    scheme.get("apply_link",""),
                "score":         round(final, 2),
                "match_percent": match_pct,
                "eligible":      eligible,
                "match_reasons": reasons,
            })
        results.sort(key=lambda x: x["score"], reverse=True)
        return results[:top_n]


_matcher = None
def get_matcher():
    global _matcher
    if _matcher is None:
        from database import get_all_schemes
        schemes = get_all_schemes()
        if not schemes:
            print("❌ No schemes in DB! Run: python build_tn_dataset.py first.")
            exit(1)
        _matcher = MLMatcher().build(schemes)
    return _matcher
