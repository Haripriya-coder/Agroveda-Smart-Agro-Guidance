"""
build_tn_dataset.py
Reads clean_schemes2.csv → filters TN schemes → saves tn_schemes.json
RUN FIRST: python build_tn_dataset.py
"""

import csv, json, re

INPUT_FILE  = "clean_schemes2.csv"
OUTPUT_JSON = "tn_schemes.json"

TN_KEYWORDS = ["tamil nadu", "tamilnadu", "govt. of tamil",
               "government of tamil", "tn agriculture"]

SCHEME_LINKS = {
    "Animal Husbandry": "https://www.myscheme.gov.in/schemes/ahtn",
    "Book Bank Scheme: I": "https://www.myscheme.gov.in/schemes/bbsi",
    "Book Bank Scheme: II": "https://www.myscheme.gov.in/schemes/bbsii",
    "Destitute Agricultural Labourers Pension Scheme": "https://www.myscheme.gov.in/schemes/dalps",
    "Distress Relief Scheme": "https://www.myscheme.gov.in/schemes/drs",
    "Distribution of Certified Seeds of Maize": "https://www.myscheme.gov.in/schemes/docsom",
    "Distribution of Certified Seeds-Oil Seeds": "https://www.myscheme.gov.in/schemes/docsosa",
    "Distribution of Manually Operated Plant Protection Equipment": "https://www.myscheme.gov.in/schemes/domoppe",
    "Distribution of Minikits At Free of Cost": "https://www.myscheme.gov.in/schemes/domafoc",
    "Distribution of Nuclear Poly Hedrosis Virus": "https://www.myscheme.gov.in/schemes/donphv",
    "Distribution of Rhizobium": "https://www.myscheme.gov.in/schemes/dor",
    "Distribution of Rhizobium Packets-Oilseeds": "https://www.myscheme.gov.in/schemes/dorpo",
    "Distribution of Soil Health Card": "https://www.myscheme.gov.in/schemes/doshc",
    "District Central Cooperative Banks and through its Branches: For SSI Units": "https://www.myscheme.gov.in/schemes/dccbbfssi",
    "Farmers Interest Group (FIG)": "https://www.myscheme.gov.in/schemes/fig",
    "Farmers Training": "https://www.myscheme.gov.in/schemes/ft",
    "Free Education Scholarship for Professional Courses (Engineering, Medical, Agriculture and Veterinary)": "https://www.myscheme.gov.in/schemes/fesfpc",
    "Generator Subsidy-Tamil Nadu": "https://www.myscheme.gov.in/schemes/gstn",
    "Integrated Pest Management Demonstration Cum Training": "https://www.myscheme.gov.in/schemes/ipmdc",
    "Integrated Scheme on Agriculture Cooperation": "https://www.myscheme.gov.in/schemes/isac",
    "Micro Nutrient Spray": "https://www.myscheme.gov.in/schemes/mns",
    "New Entrepreneur-cum-enterprise Development Scheme": "https://www.myscheme.gov.in/schemes/needs",
    "Organizing Block Demonstration": "https://www.myscheme.gov.in/schemes/obd",
    "Organizing Block Demonstration Through Department And Also Through TNAU": "https://www.myscheme.gov.in/schemes/obdtdtnau",
    "Organizing Block Demonstration on Polythene Mulch Technology in Groundnut": "https://www.myscheme.gov.in/schemes/obdpmtig",
    "Pipes Carrying Water From Source To Field": "https://www.myscheme.gov.in/schemes/pcwfsf",
    "Pipes Carrying Water From Source To Field-Pulses ISPOM": "https://www.myscheme.gov.in/schemes/pcwfsfpi",
    "Pradhan Mantri Adarsh Gram Yojana": "https://www.myscheme.gov.in/schemes/pmagy",
    "Primary Cooperative Agriculture and Rural Development Bank: For Poultry": "https://www.myscheme.gov.in/schemes/pcardbfp",
    "Primary Cooperative Agriculture and Rural Development Bank: For Power Tiller": "https://www.myscheme.gov.in/schemes/pcardbfpt",
    "Primary Cooperative Agriculture and Rural Development Bank: For Sericulture": "https://www.myscheme.gov.in/schemes/pcardbfs",
    "Primary Cooperative Agriculture and Rural Development Bank: For Tractor": "https://www.myscheme.gov.in/schemes/pcardbft",
    "Primary Cooperative Agriculture and Rural Development Bank: Jewel Loan": "https://www.myscheme.gov.in/schemes/pcardbfjl",
    "Production Of Certified Seeds": "https://www.myscheme.gov.in/schemes/pocs",
    "Production of Certified Seeds of Maize": "https://www.myscheme.gov.in/schemes/pocsom",
    "Production of Foundation Seeds": "https://www.myscheme.gov.in/schemes/pofs",
    "Production of Foundation and Certified Seeds": "https://www.myscheme.gov.in/schemes/pofacs",
    "Scheme for Plantation Development (New planting & Replanting) under Mega Food Park": "https://www.myscheme.gov.in/schemes/spdmfp",
    "Seed Multiplication Scheme of Paddy, Millets, Pulses, Oilseeds and Cotton": "https://www.myscheme.gov.in/schemes/smspmpoc",
    "Tamil Nadu Chief Minister's Fellowship Programme": "https://www.myscheme.gov.in/schemes/tncmfp",
    "Training of Farmers on Pulses Production Technologies": "https://www.myscheme.gov.in/schemes/tfoppt",
    "Training to Farmers": "https://www.myscheme.gov.in/schemes/ttf",
    "Unemployed Youth Employment Generation Programme": "https://www.myscheme.gov.in/schemes/uyegp",
    "Visit of Contract Farming Farmers to the Research Stations in Karnataka": "https://www.myscheme.gov.in/schemes/vcffrsk",
}

FALLBACK = "https://www.myscheme.gov.in/search?tags=Tamil+Nadu"

CASTE_MAP = {
    "SC":       ["scheduled caste", " sc ", "(sc)", "dalit"],
    "ST":       ["scheduled tribe", " st ", "(st)", "tribal"],
    "OBC":      ["other backward", "obc"],
    "Minority": ["minority", "muslim", "christian", "sikh", "buddhist"],
    "General":  ["general category", "all farmers", "any farmer"],
}
GENDER_MAP = {
    "Female": ["woman", "women", "female", "girl", "widow"],
    "Male":   [" male", " man ", " men "],
}
FARMER_MAP = {
    "Small/Marginal Farmer": ["small farmer", "marginal farmer", "small and marginal"],
    "Animal Husbandry":      ["animal husbandry", "livestock", "poultry", "dairy", "cattle"],
    "Horticulture":          ["horticulture", "fruit", "vegetable", "floriculture"],
    "Fisheries":             ["fishermen", "fishing", "aquaculture", "fisheries"],
    "Organic Farming":       ["organic", "natural farming", "zero budget"],
    "Sericulture":           ["sericulture", "silk"],
    "General Farmer":        ["farmer", "cultivator", "grower", "agriculture"],
}
PROBLEM_MAP = {
    "Loan/Credit":      ["loan", "credit", "finance", "financial assistance", "jewel loan"],
    "Subsidy":          ["subsidy", "subsidized", "grant", "rebate", "assistance"],
    "Insurance":        ["insurance", "coverage", "indemnity"],
    "Training":         ["training", "workshop", "seminar", "skill", "demonstration", "visit"],
    "Equipment/Tools":  ["equipment", "machinery", "tractor", "power tiller", "pump", "sprayer"],
    "Seeds/Inputs":     ["seed", "fertilizer", "pesticide", "input", "minikit", "rhizobium", "nutrient"],
    "Water/Irrigation": ["irrigation", "water", "drip", "sprinkler", "pipe"],
    "Marketing":        ["market", "price support", "procurement", "contract farming"],
    "Pension":          ["pension", "relief", "destitute"],
    "Scholarship":      ["scholarship", "fellowship", "stipend", "book bank"],
}

def extract_age(text):
    t = text.lower()
    for pat in [r'between\s+(\d+)\s+and\s+(\d+)\s+years', r'(\d+)\s+to\s+(\d+)\s+years']:
        m = re.search(pat, t)
        if m: return int(m.group(1)), int(m.group(2))
    mn = re.search(r'(?:above|minimum|at least)\s+(\d+)\s+years', t)
    mx = re.search(r'(?:below|maximum|not exceed|up to)\s+(\d+)\s+years', t)
    return (int(mn.group(1)) if mn else None), (int(mx.group(1)) if mx else None)

def extract_income(text):
    for pat in [
        r'annual\s+income\s+(?:not exceed|below|up to)\s+[₹]?\s*([\d,]+)',
        r'family\s+income\s+not exceed\s+[₹]?\s*([\d,]+)',
        r'income\s+limit\s+of\s+[₹]?\s*([\d,]+)',
    ]:
        m = re.search(pat, text.lower())
        if m:
            try: return int(m.group(1).replace(',',''))
            except: pass
    return None

def extract_cats(text, kmap):
    t = text.lower()
    return [cat for cat, kws in kmap.items() if any(kw in t for kw in kws)]

def smart_eligibility(row):
    e = row.get("Eligibility","").strip()
    if e: return e
    desc = row.get("Description","")
    found = []
    for pat in [r'[Aa]pplicant (?:must|should)[^.]*\.', r'[Bb]eneficiar(?:y|ies)[^.]*\.']:
        found.extend(re.findall(pat, desc))
    return " ".join(found[:4]) if found else "Contact nearest Agricultural Office for eligibility."

def get_link(name):
    if name in SCHEME_LINKS: return SCHEME_LINKS[name]
    for key, url in SCHEME_LINKS.items():
        if key.lower()[:35] in name.lower() or name.lower()[:35] in key.lower():
            return url
    return FALLBACK

def process(row):
    name = row.get("Scheme Name","").strip()
    combined = " ".join([row.get(k,"") for k in ["Scheme Name","Description","Eligibility","Benefits"]])
    eligibility = smart_eligibility(row)
    min_age, max_age = extract_age(combined)
    income_limit = extract_income(combined)
    castes   = extract_cats(combined, CASTE_MAP) or ["All"]
    genders  = extract_cats(combined, GENDER_MAP)
    ftypes   = extract_cats(combined, FARMER_MAP) or ["General Farmer"]
    problems = extract_cats(combined, PROBLEM_MAP)
    if not genders: genders = ["Both"]
    elif "Female" in genders and "Male" not in genders: genders = ["Female"]
    elif "Male" in genders and "Female" not in genders: genders = ["Male"]
    else: genders = ["Both"]
    return {
        "scheme_name": name, "scheme_type": "TN",
        "description": row.get("Description","").strip(),
        "benefits": row.get("Benefits","").strip(),
        "eligibility": eligibility,
        "apply_link": get_link(name),
        "min_age": min_age, "max_age": max_age,
        "income_limit": income_limit,
        "target_states": ["Tamil Nadu"],
        "caste_categories": castes,
        "target_gender": genders,
        "farmer_types": ftypes,
        "problems_addressed": problems,
        "search_text": combined.lower(),
    }

def main():
    print(f"Reading {INPUT_FILE}...")
    with open(INPUT_FILE, encoding="latin-1") as f:
        rows = list(csv.DictReader(f))
    print(f"Total rows: {len(rows)}")
    tn = [r for r in rows if any(
        kw in (r.get("Scheme Name","") + r.get("Description","") + r.get("Eligibility","") + r.get("Benefits","")).lower()
        for kw in TN_KEYWORDS)]
    print(f"TN schemes found: {len(tn)}")
    processed = [process(r) for r in tn]
    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(processed, f, ensure_ascii=False, indent=2)
    print(f"Saved → {OUTPUT_JSON} ({len(processed)} schemes)")

if __name__ == "__main__":
    main()
