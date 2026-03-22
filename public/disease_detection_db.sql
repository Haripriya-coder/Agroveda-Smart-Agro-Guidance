-- ============================================================
--  AgroVeda — Plant Disease Detection Database
--  Covers: PlantVillage + PlantDoc dataset classes
--  Severity: Low / Medium / High / Critical (4 levels)
-- ============================================================

CREATE DATABASE IF NOT EXISTS plant_disease_db CHARACTER SET utf8mb4;
USE plant_disease_db;

-- ============================================================
-- TABLE 1: plants
-- Master list of all plants in PlantVillage + PlantDoc
-- ============================================================
CREATE TABLE IF NOT EXISTS plants (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    plant_key   VARCHAR(50) UNIQUE NOT NULL,   -- e.g. 'tomato'
    common_name VARCHAR(100) NOT NULL,          -- e.g. 'Tomato'
    scientific  VARCHAR(150),                   -- e.g. 'Solanum lycopersicum'
    family      VARCHAR(100),
    description TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- TABLE 2: pathogens
-- Pests, fungi, bacteria, viruses causing disease
-- ============================================================
CREATE TABLE IF NOT EXISTS pathogens (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    pathogen_key    VARCHAR(100) UNIQUE NOT NULL,
    common_name     VARCHAR(150) NOT NULL,
    scientific_name VARCHAR(200),
    type            ENUM('fungus','bacteria','virus','mite','nematode','insect','oomycete') NOT NULL,
    description     TEXT,
    spread_mode     VARCHAR(255),   -- e.g. 'Wind, rain splash, infected seeds'
    favourable_conditions TEXT      -- e.g. 'High humidity > 80%, Temp 20-25°C'
);

-- ============================================================
-- TABLE 3: diseases
-- One row per disease class (PlantVillage + PlantDoc)
-- ============================================================
CREATE TABLE IF NOT EXISTS diseases (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    disease_key         VARCHAR(100) UNIQUE NOT NULL,  -- matches model output label
    plant_id            INT NOT NULL,
    pathogen_id         INT,
    disease_name        VARCHAR(200) NOT NULL,
    display_name        VARCHAR(200) NOT NULL,          -- user-friendly name
    dataset_source      SET('plantvillage','plantdoc'), -- which dataset has this class
    is_healthy          TINYINT(1) DEFAULT 0,           -- 1 if this is a "healthy" class
    symptoms            TEXT,
    affected_parts      VARCHAR(255),                   -- 'Leaves, Stems, Fruits'
    season              VARCHAR(100),                   -- 'Kharif, Monsoon'
    spread_risk         ENUM('low','moderate','high','very_high'),
    economic_impact     ENUM('low','moderate','high','severe'),
    image_sample_url    VARCHAR(500),
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (plant_id)    REFERENCES plants(id),
    FOREIGN KEY (pathogen_id) REFERENCES pathogens(id)
);

-- ============================================================
-- TABLE 4: pesticides
-- All pesticides from PDF1 + research paper
-- ============================================================
CREATE TABLE IF NOT EXISTS pesticides (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    pesticide_key       VARCHAR(100) UNIQUE NOT NULL,
    trade_name          VARCHAR(150) NOT NULL,
    chemical_name       VARCHAR(200),           -- active ingredient
    chemical_group      VARCHAR(150),           -- e.g. 'Organophosphate'
    pesticide_type      ENUM('insecticide','fungicide','bactericide','herbicide','organic','biologic') NOT NULL,
    mode_of_action      ENUM('systemic','contact','translaminar','systemic_contact') NOT NULL,
    formulation         VARCHAR(100),           -- e.g. '75% WP', '50% EC'
    who_class           ENUM('Ia','Ib','II','III','IV','U') DEFAULT 'III', -- toxicity class
    is_organic          TINYINT(1) DEFAULT 0,
    pre_harvest_interval_days INT,              -- days before harvest to stop spraying
    reentry_interval_hours    INT,              -- hours before re-entering field
    description         TEXT,
    created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- TABLE 5: disease_pesticide_map
-- Which pesticide treats which disease — with severity-based dosage
-- ============================================================
CREATE TABLE IF NOT EXISTS disease_pesticide_map (
    id                  INT AUTO_INCREMENT PRIMARY KEY,
    disease_id          INT NOT NULL,
    pesticide_id        INT NOT NULL,
    treatment_type      ENUM('primary','secondary','organic_alt','preventive') NOT NULL,
    severity_level      ENUM('low','medium','high','critical') NOT NULL,

    -- Dosage per severity
    dosage_amount       VARCHAR(50),    -- e.g. '0.5', '1.0-1.5'
    dosage_unit         VARCHAR(30),    -- e.g. 'ml/ltr', 'g/ltr', 'kg/acre'
    spray_frequency     VARCHAR(100),   -- e.g. 'Once every 7 days'
    spray_volume        VARCHAR(100),   -- e.g. '200-400 litres water/acre'
    application_method  VARCHAR(150),   -- e.g. 'Foliar spray', 'Soil drench'
    application_timing  VARCHAR(200),   -- e.g. 'Early morning or late evening'

    -- Safety
    protective_gear     VARCHAR(255),   -- e.g. 'Gloves, mask, goggles'
    precautions         TEXT,
    notes               TEXT,           -- extra notes e.g. 'Do not spray in rain'

    FOREIGN KEY (disease_id)   REFERENCES diseases(id),
    FOREIGN KEY (pesticide_id) REFERENCES pesticides(id),
    UNIQUE KEY uq_disease_pest_sev (disease_id, pesticide_id, severity_level, treatment_type)
);

-- ============================================================
-- TABLE 6: organic_treatments
-- Organic / bio / cultural alternatives per disease
-- ============================================================
CREATE TABLE IF NOT EXISTS organic_treatments (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    disease_id      INT NOT NULL,
    method_name     VARCHAR(200) NOT NULL,
    method_type     ENUM('bio_agent','cultural','botanical','physical','resistant_variety') NOT NULL,
    description     TEXT,
    preparation     TEXT,           -- how to prepare if applicable
    dosage          VARCHAR(200),
    frequency       VARCHAR(150),
    effectiveness   ENUM('low','moderate','high'),
    notes           TEXT,
    FOREIGN KEY (disease_id) REFERENCES diseases(id)
);

-- ============================================================
-- TABLE 7: severity_guide
-- General guide on how to assess severity per disease
-- ============================================================
CREATE TABLE IF NOT EXISTS severity_guide (
    id              INT AUTO_INCREMENT PRIMARY KEY,
    disease_id      INT NOT NULL,
    severity_level  ENUM('low','medium','high','critical') NOT NULL,
    visual_cues     TEXT,           -- what the farmer sees
    affected_area_pct VARCHAR(50),  -- e.g. '< 10% leaf area'
    yield_loss_est  VARCHAR(100),   -- e.g. '5-10%'
    urgency         VARCHAR(200),   -- e.g. 'Monitor weekly'
    action          TEXT,           -- recommended action
    FOREIGN KEY (disease_id) REFERENCES diseases(id),
    UNIQUE KEY uq_dis_sev (disease_id, severity_level)
);



-- ─── PLANTS ─────────────────────────────────────────────────
INSERT INTO plants (plant_key, common_name, scientific, family, description) VALUES
('tomato',      'Tomato',       'Solanum lycopersicum',    'Solanaceae',   'Most widely grown vegetable crop, highly susceptible to fungal and viral diseases.'),
('potato',      'Potato',       'Solanum tuberosum',       'Solanaceae',   'Tuber crop, susceptible to blight diseases especially in humid conditions.'),
('pepper_bell', 'Bell Pepper',  'Capsicum annuum',         'Solanaceae',   'Capsicum crop, susceptible to bacterial and fungal diseases.'),
('corn',        'Corn / Maize', 'Zea mays',                'Poaceae',      'Cereal crop susceptible to rust, blight and smut diseases.'),
('grape',       'Grape',        'Vitis vinifera',          'Vitaceae',     'Fruit vine susceptible to powdery mildew, downy mildew and black rot.'),
('apple',       'Apple',        'Malus domestica',         'Rosaceae',     'Deciduous fruit tree susceptible to scab, rust and fire blight.'),
('strawberry',  'Strawberry',   'Fragaria × ananassa',     'Rosaceae',     'Berry crop susceptible to leaf scorch and powdery mildew.'),
('peach',       'Peach',        'Prunus persica',          'Rosaceae',     'Stone fruit susceptible to bacterial spot and leaf curl.'),
('cherry',      'Cherry',       'Prunus avium',            'Rosaceae',     'Stone fruit susceptible to powdery mildew and leaf spot.'),
('soybean',     'Soybean',      'Glycine max',             'Fabaceae',     'Legume crop susceptible to bacterial blight and rust.'),
('squash',      'Squash',       'Cucurbita pepo',          'Cucurbitaceae','Cucurbit crop susceptible to powdery mildew.'),
('rice',        'Rice',         'Oryza sativa',            'Poaceae',      'Staple cereal crop susceptible to blast and brown spot.'),
('wheat',       'Wheat',        'Triticum aestivum',       'Poaceae',      'Cereal crop susceptible to yellow rust and leaf blight.');


-- ─── PATHOGENS ───────────────────────────────────────────────
INSERT INTO pathogens (pathogen_key, common_name, scientific_name, type, description, spread_mode, favourable_conditions) VALUES
('alternaria_solani',       'Alternaria Blight',        'Alternaria solani',            'fungus',   'Causes early blight in tomato and potato',         'Wind, rain splash, infected debris',       'Warm 24-29°C, high humidity >80%, prolonged leaf wetness'),
('phytophthora_infestans',  'Late Blight Oomycete',     'Phytophthora infestans',       'oomycete', 'Causes late blight in tomato and potato',           'Wind, rain, infected tubers',              'Cool 10-20°C, humidity >90%, wet conditions'),
('passalora_fulva',         'Leaf Mold Fungus',         'Passalora fulva',              'fungus',   'Causes leaf mold in greenhouse tomato',             'Air currents, infected plant material',    'High humidity >85%, temp 22-25°C, poor ventilation'),
('septoria_lycopersici',    'Septoria Leaf Spot',       'Septoria lycopersici',         'fungus',   'Causes septoria leaf spot in tomato',               'Rain splash, wind, contaminated tools',    'Warm 20-25°C, wet weather, prolonged leaf wetness'),
('tetranychidae',           'Two-Spotted Spider Mite',  'Tetranychus urticae',          'mite',     'Causes stippling and bronzing of leaves',           'Wind, infested plants, clothing',          'Hot dry weather >30°C, dusty conditions, water stress'),
('corynespora_cassiicola',  'Target Spot Fungus',       'Corynespora cassiicola',       'fungus',   'Causes target spot in tomato',                     'Wind, rain, infected debris',              'Warm humid conditions, temp 23-27°C'),
('tomato_mosaic_virus',     'Tomato Mosaic Virus',      'Tomato mosaic virus (ToMV)',   'virus',    'Causes mosaic patterns and distortion',             'Mechanical contact, seed, infected tools',  'Any temperature, mechanical transmission'),
('tomato_ylcv',             'Tomato Yellow Leaf Curl',  'Tomato yellow leaf curl virus','virus',    'Causes upward leaf curling and yellowing',          'Whitefly (Bemisia tabaci) vector',         'Warm weather, high whitefly population'),
('xanthomonas_campestris',  'Bacterial Spot Xantho',    'Xanthomonas campestris pv. vesicatoria','bacteria','Causes bacterial spot in pepper and tomato','Rain splash, infected seeds, wind',        'Warm 24-30°C, high humidity, frequent rain'),
('xanthomonas_gardneri',    'Bacterial Spot (Tomato)',  'Xanthomonas gardneri',         'bacteria', 'Causes bacterial spot in tomato',                  'Rain splash, contaminated tools, seed',    'Warm wet conditions, temp 25-30°C'),
('alternaria_tomatophila',  'Tomato Early Blight Alt.', 'Alternaria tomatophila',       'fungus',   'Causes early blight specifically in tomato',       'Wind, rain, infected debris',              'Warm 24-29°C, high humidity'),
('blumeria_graminis',       'Powdery Mildew Fungus',    'Blumeria graminis',            'fungus',   'Causes powdery mildew on cereals',                 'Wind-dispersed conidia',                   'Moderate temp 15-22°C, low humidity, dry conditions'),
('puccinia_striiformis',    'Yellow/Stripe Rust',       'Puccinia striiformis',         'fungus',   'Causes stripe rust on wheat and cereals',           'Wind-dispersed urediniospores',            'Cool 10-15°C, dew, high humidity'),
('plasmopara_viticola',     'Grape Downy Mildew',       'Plasmopara viticola',          'oomycete', 'Causes downy mildew in grapevines',                'Rain splash, wind',                        'Warm 20-25°C, rainfall, leaf wetness'),
('uncinula_necator',        'Grape Powdery Mildew',     'Uncinula necator',             'fungus',   'Causes powdery mildew in grapevines',              'Wind-dispersed conidia',                   'Warm dry weather 20-27°C'),
('venturia_inaequalis',     'Apple Scab Fungus',        'Venturia inaequalis',          'fungus',   'Causes apple scab',                                'Ascospores released in wet spring weather', 'Wet spring, temp 13-24°C'),
('colletotrichum_sp',       'Anthracnose Fungus',       'Colletotrichum spp.',          'fungus',   'Causes anthracnose in various crops',              'Rain, wind, infected plant material',      'Warm humid conditions 25-30°C'),
('cercospora_sp',           'Cercospora Leaf Spot',     'Cercospora spp.',              'fungus',   'Causes leaf spot diseases in many crops',           'Wind, rain, infected debris',              'Warm 25-30°C, high humidity'),
('fusarium_sp',             'Fusarium Wilt/Rot',        'Fusarium oxysporum',           'fungus',   'Causes wilt and root rot',                         'Soil, infected seeds, water',              'Warm soil 25-30°C, poor drainage'),
('pseudomonas_syringae',    'Bacterial Blight',         'Pseudomonas syringae',         'bacteria', 'Causes bacterial blight in various crops',          'Rain, wind, infected seeds',               'Cool wet conditions 12-25°C');


-- ─── DISEASES (PlantVillage + PlantDoc classes) ───────────────
INSERT INTO diseases (disease_key, plant_id, pathogen_id, disease_name, display_name, dataset_source, is_healthy, symptoms, affected_parts, season, spread_risk, economic_impact) VALUES

-- TOMATO (plant_id=1)
('tomato_bacterial_spot',       1, (SELECT id FROM pathogens WHERE pathogen_key='xanthomonas_gardneri'),
 'Tomato Bacterial Spot',       'Bacterial Spot',       'plantvillage,plantdoc', 0,
 'Small water-soaked spots turning dark brown with yellow halo; spots may coalesce; fruit lesions are raised and scabby',
 'Leaves, Stems, Fruits',       'Kharif, Monsoon',      'high',     'high'),

('tomato_early_blight',         1, (SELECT id FROM pathogens WHERE pathogen_key='alternaria_tomatophila'),
 'Tomato Early Blight',         'Early Blight',         'plantvillage,plantdoc', 0,
 'Brown concentric ring spots (target-board pattern) on older lower leaves; yellowing around lesions; defoliation',
 'Leaves, Stems',               'Kharif, Rabi',         'moderate', 'high'),

('tomato_late_blight',          1, (SELECT id FROM pathogens WHERE pathogen_key='phytophthora_infestans'),
 'Tomato Late Blight',          'Late Blight',          'plantvillage,plantdoc', 0,
 'Water-soaked greyish-green lesions turning brown; white mold on underside in humid conditions; rapid destruction',
 'Leaves, Stems, Fruits',       'Kharif, Monsoon',      'very_high', 'severe'),

('tomato_leaf_mold',            1, (SELECT id FROM pathogens WHERE pathogen_key='passalora_fulva'),
 'Tomato Leaf Mold',            'Leaf Mold',            'plantvillage', 0,
 'Pale greenish-yellow spots on upper leaf surface; olive-green to brown velvety mold on underside',
 'Leaves',                      'Year-round (greenhouse)', 'moderate', 'moderate'),

('tomato_septoria_leaf_spot',   1, (SELECT id FROM pathogens WHERE pathogen_key='septoria_lycopersici'),
 'Tomato Septoria Leaf Spot',   'Septoria Leaf Spot',   'plantvillage,plantdoc', 0,
 'Small circular spots with dark brown border and grey center with tiny black dots (pycnidia); severe defoliation',
 'Leaves',                      'Kharif, Monsoon',      'high',     'high'),

('tomato_spider_mite',          1, (SELECT id FROM pathogens WHERE pathogen_key='tetranychidae'),
 'Tomato Two Spotted Spider Mite','Spider Mite Damage',  'plantvillage', 0,
 'Fine stippling/bronzing on leaves; fine webbing on undersides; leaves turn yellow, brown and drop',
 'Leaves',                      'Summer, Zaid',         'high',     'moderate'),

('tomato_target_spot',          1, (SELECT id FROM pathogens WHERE pathogen_key='corynespora_cassiicola'),
 'Tomato Target Spot',          'Target Spot',          'plantvillage,plantdoc', 0,
 'Circular brown lesions with concentric rings and yellow halo; dark brown spots on fruits',
 'Leaves, Fruits',              'Kharif',               'moderate', 'moderate'),

('tomato_yellow_leaf_curl',     1, (SELECT id FROM pathogens WHERE pathogen_key='tomato_ylcv'),
 'Tomato Yellow Leaf Curl Virus','Yellow Leaf Curl Virus','plantvillage,plantdoc', 0,
 'Upward curling and yellowing of leaves; stunted growth; flowers may drop; no fruit set',
 'Leaves, Whole Plant',         'Summer, Kharif',       'very_high', 'severe'),

('tomato_mosaic_virus',         1, (SELECT id FROM pathogens WHERE pathogen_key='tomato_mosaic_virus'),
 'Tomato Mosaic Virus',         'Mosaic Virus',         'plantvillage,plantdoc', 0,
 'Mosaic pattern of light and dark green; leaf distortion; stunted growth; mottled fruits',
 'Leaves, Fruits',              'Year-round',           'high',     'high'),

('tomato_healthy',              1, NULL,
 'Tomato Healthy',              'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- POTATO (plant_id=2)
('potato_early_blight',         2, (SELECT id FROM pathogens WHERE pathogen_key='alternaria_solani'),
 'Potato Early Blight',         'Early Blight',         'plantvillage,plantdoc', 0,
 'Dark brown circular spots with concentric rings (target pattern) on older leaves; yellowing and defoliation',
 'Leaves, Tubers',              'Kharif',               'moderate', 'high'),

('potato_late_blight',          2, (SELECT id FROM pathogens WHERE pathogen_key='phytophthora_infestans'),
 'Potato Late Blight',          'Late Blight',          'plantvillage,plantdoc', 0,
 'Pale green water-soaked lesions; white sporulation on underside; rapid browning; tuber rot with reddish-brown discoloration',
 'Leaves, Stems, Tubers',       'Kharif, Monsoon',      'very_high', 'severe'),

('potato_healthy',              2, NULL,
 'Potato Healthy',              'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- BELL PEPPER (plant_id=3)
('pepper_bacterial_spot',       3, (SELECT id FROM pathogens WHERE pathogen_key='xanthomonas_campestris'),
 'Pepper Bell Bacterial Spot',  'Bacterial Spot',       'plantvillage,plantdoc', 0,
 'Water-soaked spots turning brown with yellow halo; spots on fruits are raised and scabby; defoliation',
 'Leaves, Fruits, Stems',       'Kharif, Monsoon',      'high',     'high'),

('pepper_healthy',              3, NULL,
 'Pepper Bell Healthy',         'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- CORN (plant_id=4)
('corn_common_rust',            4, (SELECT id FROM pathogens WHERE pathogen_key='puccinia_striiformis'),
 'Corn Common Rust',            'Common Rust',          'plantvillage,plantdoc', 0,
 'Powdery brick-red to brown pustules on both leaf surfaces; severe infection causes premature drying',
 'Leaves',                      'Kharif, Monsoon',      'moderate', 'moderate'),

('corn_gray_leaf_spot',         4, (SELECT id FROM pathogens WHERE pathogen_key='cercospora_sp'),
 'Corn Gray Leaf Spot',         'Gray Leaf Spot',       'plantvillage,plantdoc', 0,
 'Rectangular grey-tan lesions running parallel to leaf veins; leaves die prematurely',
 'Leaves',                      'Kharif',               'moderate', 'high'),

('corn_northern_blight',        4, (SELECT id FROM pathogens WHERE pathogen_key='alternaria_solani'),
 'Corn Northern Leaf Blight',   'Northern Leaf Blight', 'plantvillage,plantdoc', 0,
 'Long cigar-shaped grey-green lesions (2.5-15 cm); lesions turn tan with dark borders; severe defoliation',
 'Leaves',                      'Kharif, Monsoon',      'high',     'high'),

('corn_healthy',                4, NULL,
 'Corn Healthy',                'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- GRAPE (plant_id=5)
('grape_black_rot',             5, (SELECT id FROM pathogens WHERE pathogen_key='colletotrichum_sp'),
 'Grape Black Rot',             'Black Rot',            'plantvillage,plantdoc', 0,
 'Brown circular lesions with dark border on leaves; fruit shrivels to black mummies',
 'Leaves, Fruits',              'Kharif, Monsoon',      'high',     'severe'),

('grape_esca',                  5, (SELECT id FROM pathogens WHERE pathogen_key='fusarium_sp'),
 'Grape Esca (Black Measles)',  'Esca / Black Measles', 'plantvillage,plantdoc', 0,
 'Interveinal chlorosis with brown necrotic margins (tiger-stripe pattern); internal wood discoloration',
 'Leaves, Wood',                'Year-round',           'low',      'severe'),

('grape_leaf_blight',           5, (SELECT id FROM pathogens WHERE pathogen_key='plasmopara_viticola'),
 'Grape Leaf Blight (Isariopsis)','Leaf Blight',        'plantvillage,plantdoc', 0,
 'Brown irregular leaf spots; downy white growth on underside; defoliation; fruit losses',
 'Leaves, Fruits',              'Kharif, Monsoon',      'high',     'high'),

('grape_healthy',               5, NULL,
 'Grape Healthy',               'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- APPLE (plant_id=6)
('apple_scab',                  6, (SELECT id FROM pathogens WHERE pathogen_key='venturia_inaequalis'),
 'Apple Scab',                  'Apple Scab',           'plantvillage,plantdoc', 0,
 'Olive-green to black scabby lesions on leaves and fruits; severe defoliation; cracked scabby fruit',
 'Leaves, Fruits',              'Rabi, Spring',         'high',     'severe'),

('apple_black_rot',             6, (SELECT id FROM pathogens WHERE pathogen_key='colletotrichum_sp'),
 'Apple Black Rot',             'Black Rot',            'plantvillage,plantdoc', 0,
 'Purple spots on leaves enlarging with brown centres; fruit rot starting at calyx end turning black',
 'Leaves, Fruits',              'Kharif',               'moderate', 'high'),

('apple_cedar_rust',            6, (SELECT id FROM pathogens WHERE pathogen_key='puccinia_striiformis'),
 'Apple Cedar Rust',            'Cedar Apple Rust',     'plantvillage,plantdoc', 0,
 'Yellow-orange spots on upper leaf surface; tube-like structures on underside; premature defoliation',
 'Leaves, Fruits',              'Rabi, Spring',         'moderate', 'moderate'),

('apple_healthy',               6, NULL,
 'Apple Healthy',               'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- STRAWBERRY (plant_id=7)
('strawberry_leaf_scorch',      7, (SELECT id FROM pathogens WHERE pathogen_key='cercospora_sp'),
 'Strawberry Leaf Scorch',      'Leaf Scorch',          'plantvillage,plantdoc', 0,
 'Small dark purple spots; spots coalesce causing irregular necrotic patches; leaf margins turn brown/scorched',
 'Leaves',                      'Monsoon, Rabi',        'moderate', 'moderate'),

('strawberry_healthy',          7, NULL,
 'Strawberry Healthy',          'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- PEACH (plant_id=8)
('peach_bacterial_spot',        8, (SELECT id FROM pathogens WHERE pathogen_key='xanthomonas_campestris'),
 'Peach Bacterial Spot',        'Bacterial Spot',       'plantvillage,plantdoc', 0,
 'Water-soaked spots on leaves turning angular dark brown; shot-hole appearance; fruit pitting and cracking',
 'Leaves, Fruits',              'Rabi, Spring',         'high',     'high'),

('peach_healthy',               8, NULL,
 'Peach Healthy',               'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- CHERRY (plant_id=9)
('cherry_powdery_mildew',       9, (SELECT id FROM pathogens WHERE pathogen_key='blumeria_graminis'),
 'Cherry Powdery Mildew',       'Powdery Mildew',       'plantvillage,plantdoc', 0,
 'White powdery coating on leaves and shoots; distorted young leaves; premature leaf drop',
 'Leaves, Shoots',              'Rabi, Summer',         'moderate', 'moderate'),

('cherry_healthy',              9, NULL,
 'Cherry Healthy',              'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- SOYBEAN (plant_id=10)
('soybean_healthy',             10, NULL,
 'Soybean Healthy',             'Healthy',              'plantvillage,plantdoc', 1,
 'No symptoms — plant is healthy',
 NULL, NULL, 'low', 'low'),

-- SQUASH (plant_id=11)
('squash_powdery_mildew',       11, (SELECT id FROM pathogens WHERE pathogen_key='blumeria_graminis'),
 'Squash Powdery Mildew',       'Powdery Mildew',       'plantvillage,plantdoc', 0,
 'White powdery patches on upper and lower leaf surfaces; leaves yellow and wither; reduced fruit set',
 'Leaves, Stems',               'Summer, Zaid',         'high',     'moderate');


-- ─── PESTICIDES ──────────────────────────────────────────────
INSERT INTO pesticides (pesticide_key, trade_name, chemical_name, chemical_group, pesticide_type, mode_of_action, formulation, who_class, is_organic, pre_harvest_interval_days, reentry_interval_hours, description) VALUES

-- FUNGICIDES
('mancozeb',        'IM-45 / Indofil M-45',     'Mancozeb',                     'Dithiocarbamate',      'fungicide',    'contact',          '75% WP',       'III',  0, 7,  24, 'Broad-spectrum contact fungicide for blights, DM, leaf spots'),
('carbendazim',     'Bavistin',                  'Carbendazim',                  'Benzimidazole',        'fungicide',    'systemic',         '50% WP',       'III',  0, 14, 12, 'Systemic fungicide for blast, blight, PM, rots, wilts'),
('chlorothalonil',  'Kavach',                    'Chlorothalonil',               'Chloronitrile',        'fungicide',    'contact',          '75% WP',       'II',   0, 14, 48, 'Contact fungicide for fruit rots, rust, blight, DM'),
('azoxystrobin',    'Amistar',                   'Azoxystrobin',                 'Strobilurin',          'fungicide',    'systemic',         '23% SC',       'IV',   0, 7,  4,  'Broad-spectrum systemic fungicide for DM, PM in vegetables'),
('copper_hydroxide','Kocide',                    'Copper Hydroxide',             'Inorganic Copper',     'bactericide',  'contact',          '77% WP',       'III',  0, 3,  24, 'Contact bactericide/fungicide for anthracnose, cercospora, leaf spot'),
('propiconazole',   'Tilt',                      'Propiconazole',                'Triazole',             'fungicide',    'systemic',         '25% EC',       'III',  0, 14, 12, 'Systemic fungicide for rust, leaf spots, blight'),
('tebuconazole',    'Folicur',                   'Tebuconazole',                 'Triazole',             'fungicide',    'systemic',         '25.9% EC',     'III',  0, 14, 12, 'Systemic fungicide for tikka, rust, sheath blight, dieback, anthracnose'),
('copper_oxychloride','Blitox',                  'Copper Oxychloride',           'Inorganic Copper',     'fungicide',    'contact',          '50% WP',       'III',  0, 7,  24, 'Contact fungicide for rots, leaf spots, damping off'),
('metalaxyl_mancozeb','Ridomil',                 'Metalaxyl + Mancozeb',         'Phenylamide + Dithiocarbamate','fungicide','systemic_contact','4%+64% WP',  'III',  0, 14, 24, 'Combined systemic+contact for wilts, DM, fruit rot, late blight'),
('tricyclazole',    'Beam',                      'Tricyclazole',                 'Triazole',             'fungicide',    'systemic',         '75% WP',       'III',  0, 14, 12, 'Systemic fungicide specifically for paddy blast and sheath blight'),
('hexaconazole',    'Contaf',                    'Hexaconazole',                 'Triazole',             'fungicide',    'systemic',         '5% EC',        'III',  0, 14, 12, 'Systemic triazole fungicide for powdery mildew'),
('iprodione',       'Rovral',                    'Iprodione',                    'Dicarboximide',        'fungicide',    'contact',          '50% WP',       'III',  0, 7,  24, 'Contact fungicide for botrytis, damping off, wilt, blight, molds'),
('cymoxanil_mancozeb','Curzate M8',              'Cymoxanil + Mancozeb',         'Cyanoacetamide + Dithiocarbamate','fungicide','systemic_contact','8%+64% WP','III',0, 7, 24, 'For late blight and downy mildew'),
('wettable_sulphur','Sulfex / Wettable Sulphur', 'Wettable Sulphur',             'Inorganic Sulphur',    'fungicide',    'contact',          '80% WP',       'U',    1, 3,  24, 'Contact fungicide/miticide for PM and mites. Organic-approved.'),
('streptomycin',    'Streptocycline',            'Streptomycin + Tetracycline',  'Antibiotic',           'bactericide',  'systemic',         '90%+10% SP',   'III',  0, 7,  12, 'For bacterial diseases. Use with care to avoid resistance.'),

-- INSECTICIDES / MITICIDES
('imidacloprid',    'Confidor / Admire',         'Imidacloprid',                 'Neonicotinoid',        'insecticide',  'systemic',         '17.8% SL',     'II',   0, 21, 48, 'Systemic insecticide for sucking pests, whitefly, aphids'),
('abamectin',       'Vertimac',                  'Abamectin',                    'Avermectin',           'insecticide',  'contact',          '1.9% EC',      'Ib',   0, 14, 48, 'For spider mites and leaf miners in ornamentals and vegetables'),
('chlorpyrifos',    'Dursban',                   'Chlorpyrifos',                 'Organophosphate',      'insecticide',  'contact',          '20% EC',       'II',   0, 21, 24, 'Broad-spectrum for leaf hopper, BPH, termites, sucking pests'),
('lambda_cyhalothrin','Karate',                  'Lambda-cyhalothrin',           'Pyrethroid',           'insecticide',  'contact',          '5% EC',        'II',   0, 14, 24, 'Contact insecticide for borer, weevils, aphids, jassids, thrips, whiteflies'),
('deltamethrin',    'Decis',                     'Deltamethrin',                 'Pyrethroid',           'insecticide',  'contact',          '2.8% EC',      'II',   0, 7,  24, 'Contact insecticide for leaf miners, whiteflies'),
('thiamethoxam',    'Actara',                    'Thiamethoxam',                 'Neonicotinoid',        'insecticide',  'systemic',         '25% WG',       'III',  0, 21, 12, 'Systemic insecticide for sucking pests, aphids, hoppers, whitefly, root grub'),
('fipronil',        'Regent / Jump',             'Fipronil',                     'Phenylpyrazole',       'insecticide',  'systemic_contact', '5% SC',        'II',   0, 28, 12, 'For borer, bollworm, sucking pests'),
('spiromesifen',    'Oberan',                    'Spiromesifen',                 'Ketoenol',             'insecticide',  'contact',          '22.9% SC',     'IV',   0, 7,  4,  'Specifically for mites and whiteflies'),
('bifenthrin',      'Brigade',                   'Bifenthrin',                   'Pyrethroid',           'insecticide',  'contact',          '10% EC',       'II',   0, 14, 24, 'For spider mites, borer, sucking pests'),

-- ORGANIC / BIO
('neem_oil',        'Neem Oil / Neem Top',       'Azadirachtin (Neem seed extract)','Botanical',         'organic',      'contact',          '5% EC',        'U',    1, 0,  4,  'Broad-spectrum organic insecticide/fungicide. Safe for beneficial insects.'),
('trichoderma',     'Trichoderma / Nisarga',     'Trichoderma viridae',          'Bio-fungicide',        'organic',      'contact',          '1% WP',        'U',    1, 0,  0,  'Bio-fungicide for seed treatment against rot, wilt, damping off'),
('bacillus_thuringiensis','Lipel / Delfin',      'Bacillus thuringiensis',        'Bio-insecticide',      'biologic',     'contact',          '0.5% WP',      'U',    1, 0,  0,  'Biological insecticide for bollworm, borer, leaf roller, DBM'),
('copper_soap',     'Copper Soap Fungicide',     'Copper octanoate',             'Inorganic Copper',     'organic',      'contact',          '10% EC',       'IV',   1, 1,  4,  'Organic-approved copper fungicide for bacterial and fungal diseases'),
('bordeaux_mixture','Bordeaux Mixture',          'Copper sulphate + Lime',       'Inorganic Copper',     'organic',      'contact',          '1% solution',  'U',    1, 7,  24, 'Traditional broad-spectrum fungicide/bactericide. Preventive use.');


-- ─── DISEASE PESTICIDE MAP (Severity-based dosage) ───────────
-- TOMATO EARLY BLIGHT
INSERT INTO disease_pesticide_map (disease_id, pesticide_id, treatment_type, severity_level, dosage_amount, dosage_unit, spray_frequency, spray_volume, application_method, application_timing, protective_gear, notes) VALUES
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',    'low',      '1.5',      'g/ltr',    'Every 10-14 days',         '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Preventive application at first sign'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',    'medium',   '2.0',      'g/ltr',    'Every 7-10 days',          '250 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask, goggles','Ensure full leaf coverage'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',    'high',     '2.5',      'g/ltr',    'Every 5-7 days',           '300 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Rotate with systemic fungicide'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',    'critical', '2.5',      'g/ltr',    'Every 4-5 days',           '400 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Combine with azoxystrobin. Remove infected leaves.'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='azoxystrobin'),       'secondary',  'medium',   '1.0',      'ml/ltr',   'Every 10 days',            '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Alternate with contact fungicide'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='azoxystrobin'),       'secondary',  'high',     '1.0',      'ml/ltr',   'Every 7 days',             '250 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask, goggles','Max 4 sprays per season'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='azoxystrobin'),       'secondary',  'critical', '1.0',      'ml/ltr',   'Every 5-7 days',           '300 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Do not exceed label rate'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='neem_oil'),           'organic_alt','low',      '5.0',      'ml/ltr',   'Every 7 days',             '200 litres/acre',  'Foliar spray',     'Evening',              'Gloves',               'Add 2-3 drops soap as emulsifier'),
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='copper_oxychloride'), 'preventive', 'low',      '2.5',      'ml/ltr',   'Every 14 days preventive', '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Apply before rainy season');

-- TOMATO LATE BLIGHT
INSERT INTO disease_pesticide_map (disease_id, pesticide_id, treatment_type, severity_level, dosage_amount, dosage_unit, spray_frequency, spray_volume, application_method, application_timing, protective_gear, notes) VALUES
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',    'low',      '1.0',      'g/ltr',    'Every 7-10 days',          '250 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Apply at first sign of disease'),
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',    'medium',   '1.25',     'g/ltr',    'Every 7 days',             '300 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask, goggles','Ensure coverage of undersides'),
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',    'high',     '1.5',      'g/ltr',    'Every 5-7 days',           '350 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Remove and destroy infected plants'),
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',    'critical', '1.5',      'g/ltr',    'Every 4-5 days',           '400 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Emergency: uproot severely infected plants. Alert neighbors.'),
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='cymoxanil_mancozeb'),  'secondary',  'high',     '3.0',      'g/ltr',    'Every 5-7 days',           '300 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Alternate with Ridomil to avoid resistance'),
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='cymoxanil_mancozeb'),  'secondary',  'critical', '3.0',      'g/ltr',    'Every 4 days',             '400 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Last resort before crop destruction'),
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='bordeaux_mixture'),    'organic_alt','low',      '10.0',     'g/ltr',    'Every 10 days preventive', '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         '1% Bordeaux mixture. Preventive only.'),
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'),    'preventive', 'low',      '2.0',      'g/ltr',    'Every 14 days',            '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Apply before disease onset');

-- TOMATO BACTERIAL SPOT
INSERT INTO disease_pesticide_map (disease_id, pesticide_id, treatment_type, severity_level, dosage_amount, dosage_unit, spray_frequency, spray_volume, application_method, application_timing, protective_gear, notes) VALUES
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'),  'primary',    'low',      '2.0',      'g/ltr',    'Every 10-14 days',         '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Start at first symptom appearance'),
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'),  'primary',    'medium',   '2.5',      'g/ltr',    'Every 7-10 days',          '250 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask, goggles','Thorough coverage of all plant parts'),
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'),  'primary',    'high',     '3.0',      'g/ltr',    'Every 5-7 days',           '300 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Combine with streptocycline for better control'),
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'),  'primary',    'critical', '3.0',      'g/ltr',    'Every 4-5 days',           '400 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Remove heavily infected leaves. Use certified disease-free seeds next season.'),
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='streptomycin'),      'secondary',  'medium',   '0.1',      'g/ltr',    'Every 7 days',             '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Max 3 applications. Avoid resistance.'),
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='streptomycin'),      'secondary',  'high',     '0.1',      'g/ltr',    'Every 5-7 days',           '250 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Alternate copper + streptomycin'),
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_soap'),       'organic_alt','low',      '5.0',      'ml/ltr',   'Every 7 days',             '200 litres/acre',  'Foliar spray',     'Evening',              'Gloves',               'Organic-approved copper soap'),
((SELECT id FROM diseases WHERE disease_key='tomato_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='bordeaux_mixture'),  'preventive', 'low',      '10.0',     'g/ltr',    'Every 14 days',            '200 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Preventive Bordeaux mixture');

-- TOMATO SPIDER MITE
INSERT INTO disease_pesticide_map (disease_id, pesticide_id, treatment_type, severity_level, dosage_amount, dosage_unit, spray_frequency, spray_volume, application_method, application_timing, protective_gear, notes) VALUES
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='abamectin'),        'primary',    'low',      '0.25',     'ml/ltr',   'Every 10-14 days',         '200 litres/acre',  'Foliar spray targeting undersides','Early morning', 'Gloves, mask, goggles','Focus spray on leaf undersides where mites live'),
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='abamectin'),        'primary',    'medium',   '0.4',      'ml/ltr',   'Every 7-10 days',          '250 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Mites develop resistance quickly — rotate miticides'),
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='abamectin'),        'primary',    'high',     '0.5',      'ml/ltr',   'Every 5-7 days',           '300 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Apply 2-3 consecutive sprays'),
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='abamectin'),        'primary',    'critical', '0.5',      'ml/ltr',   'Every 4-5 days',           '400 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Emergency: also use spiromesifen alternately'),
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='spiromesifen'),     'secondary',  'medium',   '0.2',      'ml/ltr',   'Every 10 days',            '250 litres/acre',  'Foliar spray',     'Early morning',        'Gloves, mask',         'Excellent miticide — alternate with abamectin'),
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='spiromesifen'),     'secondary',  'high',     '0.2',      'ml/ltr',   'Every 7 days',             '300 litres/acre',  'Foliar spray',     'Early morning',        'Full PPE',             'Kills eggs and adults'),
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='wettable_sulphur'), 'organic_alt','low',      '2.0',      'g/ltr',    'Every 7 days',             '200 litres/acre',  'Foliar spray',     'Evening (not in heat)', 'Gloves',              'Do not apply in temperature >35°C — phytotoxic'),
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),(SELECT id FROM pesticides WHERE pesticide_key='neem_oil'),         'organic_alt','medium',   '5.0',      'ml/ltr',   'Every 5-7 days',           '250 litres/acre',  'Foliar spray',     'Evening',              'Gloves',               'Neem oil disrupts mite reproduction');

-- PEPPER BACTERIAL SPOT
INSERT INTO disease_pesticide_map (disease_id, pesticide_id, treatment_type, severity_level, dosage_amount, dosage_unit, spray_frequency, spray_volume, application_method, application_timing, protective_gear, notes) VALUES
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'), 'primary',   'low',      '2.0',  'g/ltr', 'Every 10-14 days', '200 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask',         'Use certified disease-free seeds'),
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'), 'primary',   'medium',   '2.5',  'g/ltr', 'Every 7-10 days',  '250 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask, goggles','Drench soil around base also'),
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'), 'primary',   'high',     '3.0',  'g/ltr', 'Every 5-7 days',   '300 litres/acre', 'Foliar spray', 'Early morning', 'Full PPE',             'Combine with streptomycin'),
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_hydroxide'), 'primary',   'critical', '3.0',  'g/ltr', 'Every 4-5 days',   '400 litres/acre', 'Foliar spray', 'Early morning', 'Full PPE',             'Remove badly infected plants. Disinfect tools.'),
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='streptomycin'),     'secondary', 'high',     '0.1',  'g/ltr', 'Every 5-7 days',   '250 litres/acre', 'Foliar spray', 'Early morning', 'Full PPE',             'Max 3 applications to prevent resistance'),
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='copper_soap'),      'organic_alt','low',     '5.0',  'ml/ltr','Every 7 days',     '200 litres/acre', 'Foliar spray', 'Evening',       'Gloves',               'Organic copper soap alternative'),
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),(SELECT id FROM pesticides WHERE pesticide_key='bordeaux_mixture'), 'preventive','low',      '10.0', 'g/ltr', 'Every 14 days',    '200 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask',         'Preventive before monsoon');

-- POTATO LATE BLIGHT
INSERT INTO disease_pesticide_map (disease_id, pesticide_id, treatment_type, severity_level, dosage_amount, dosage_unit, spray_frequency, spray_volume, application_method, application_timing, protective_gear, notes) VALUES
((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',   'low',      '1.0',  'g/ltr', 'Every 7-10 days',  '250 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask',         'Begin application when conditions favour blight'),
((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',   'medium',   '1.25', 'g/ltr', 'Every 7 days',     '300 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask, goggles','Cover all leaf surfaces'),
((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',   'high',     '1.5',  'g/ltr', 'Every 5-7 days',   '350 litres/acre', 'Foliar spray', 'Early morning', 'Full PPE',             'Hill up soil to protect tubers'),
((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='metalaxyl_mancozeb'),  'primary',   'critical', '1.5',  'g/ltr', 'Every 4 days',     '400 litres/acre', 'Foliar spray', 'Early morning', 'Full PPE',             'Emergency — stop irrigation. Destroy haulms 2 weeks before harvest.'),
((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),            'secondary', 'medium',   '2.0',  'g/ltr', 'Alternate with Ridomil', '250 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask', 'Prevents resistance when alternated'),
((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),(SELECT id FROM pesticides WHERE pesticide_key='bordeaux_mixture'),    'organic_alt','low',     '10.0', 'g/ltr', 'Every 10 days',    '200 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask',         'Traditional organic option. 1% Bordeaux mixture.');

-- POTATO EARLY BLIGHT
INSERT INTO disease_pesticide_map (disease_id, pesticide_id, treatment_type, severity_level, dosage_amount, dosage_unit, spray_frequency, spray_volume, application_method, application_timing, protective_gear, notes) VALUES
((SELECT id FROM diseases WHERE disease_key='potato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',   'low',      '1.5',  'g/ltr', 'Every 10-14 days', '200 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask',         'Apply preventively from 30 days after planting'),
((SELECT id FROM diseases WHERE disease_key='potato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',   'medium',   '2.0',  'g/ltr', 'Every 7-10 days',  '250 litres/acre', 'Foliar spray', 'Early morning', 'Gloves, mask, goggles','Ensure good canopy coverage'),
((SELECT id FROM diseases WHERE disease_key='potato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',   'high',     '2.5',  'g/ltr', 'Every 5-7 days',   '300 litres/acre', 'Foliar spray', 'Early morning', 'Full PPE',             'Remove and destroy lower infected leaves'),
((SELECT id FROM diseases WHERE disease_key='potato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='mancozeb'),           'primary',   'critical', '2.5',  'g/ltr', 'Every 4-5 days',   '400 litres/acre', 'Foliar spray', 'Early morning', 'Full PPE',             'Switch to azoxystrobin — resistance possible'),
((SELECT id FROM diseases WHERE disease_key='potato_early_blight'),(SELECT id FROM pesticides WHERE pesticide_key='trichoderma'),        'organic_alt','low',     '4.0',  'g/kg seed', 'Seed treatment', 'Seed treatment',  'Seed treatment',  'Before planting', 'Gloves',   'Trichoderma seed treatment reduces soil-borne infection');


-- ─── ORGANIC TREATMENTS ──────────────────────────────────────
INSERT INTO organic_treatments (disease_id, method_name, method_type, description, preparation, dosage, frequency, effectiveness, notes) VALUES

-- Tomato early blight organic
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),
 'Neem Oil Spray',                  'botanical',
 'Neem oil acts as antifungal and repellent for disease vectors',
 'Mix 5ml neem oil + 2ml liquid soap in 1 litre water. Shake well.',
 '5 ml/ltr',    'Every 7 days',     'moderate',
 'Apply in evening to avoid phytotoxicity. Test on small area first.'),

((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),
 'Remove infected leaves',          'cultural',
 'Manually remove lower infected leaves to slow disease spread',
 'Identify leaves with spots. Remove cleanly with scissors/knife. Dispose away from field.',
 'All visibly infected leaves',     'As soon as spotted',   'high',
 'Disinfect cutting tools between plants with 70% alcohol'),

((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),
 'Mulching',                        'cultural',
 'Organic mulch reduces rain splash which spreads Alternaria spores',
 'Apply 5-8 cm layer of straw/dried leaves around plant base',
 '5-8 cm layer',                    'Once per season',      'moderate',
 'Keep mulch 5cm away from stem to avoid collar rot'),

((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),
 'Trichoderma Soil Application',    'bio_agent',
 'Trichoderma viridae competes with Alternaria in soil',
 'Mix Trichoderma formulation with well-composted FYM (1:10 ratio)',
 '2.5 kg Trichoderma + 25 kg FYM/acre', 'Once before planting', 'moderate',
 'Most effective as preventive measure. Not curative.'),

-- Tomato late blight organic
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),
 'Bordeaux Mixture Spray',          'botanical',
 'Traditional copper-lime mixture. Effective preventive for blight.',
 'Dissolve 100g copper sulphate in 5L water + 100g lime in 5L water. Mix together.',
 '1% solution (10 g/ltr)',          'Every 10 days preventive', 'moderate',
 'Apply BEFORE disease onset. Not effective once severe.'),

((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),
 'Remove infected plant material',  'cultural',
 'Destroy infected plants to prevent spreading of Phytophthora spores',
 'Uproot heavily infected plants. Burn or bury deep away from field.',
 'All severely infected plants',    'Immediately on detection', 'high',
 'DO NOT compost infected material'),

((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'),
 'Resistant Varieties',             'resistant_variety',
 'Use resistant tomato varieties to avoid late blight',
 'Choose varieties: PKM-1, CO-3, Arka Rakshak, Pusa Hybrid-1',
 'Planting',                        'Once per season',      'high',
 'Most cost-effective long-term solution'),

-- Tomato spider mite organic
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),
 'Neem Oil Spray',                  'botanical',
 'Neem oil disrupts mite lifecycle and acts as repellent',
 'Mix 10ml neem oil + 3ml soap in 1 litre water',
 '10 ml/ltr',   'Every 5-7 days',   'moderate',
 'Spray on leaf undersides where mites congregate'),

((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),
 'Water Spray / Hosing',            'physical',
 'Strong water spray dislodges mites from plants',
 'Use garden hose with strong jet. Focus on leaf undersides.',
 'Strong jet spray',                'Daily for 1 week',     'low',
 'Most effective for mild infestations. Follow with neem oil.'),

((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'),
 'Wettable Sulphur Dusting',        'botanical',
 'Sulphur is an effective organic miticide',
 'Apply wettable sulphur powder or spray',
 '2-5 g/ltr',   'Every 7 days',     'moderate',
 'DO NOT apply in temperature >35°C or within 2 weeks of oil sprays'),

-- Pepper bacterial spot organic
((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),
 'Copper-based Organic Spray',      'botanical',
 'Copper soap or Bordeaux mixture for bacterial control',
 'Prepare 1% Bordeaux mixture or use copper soap at 5ml/ltr',
 '5 ml/ltr copper soap',            'Every 7-10 days',      'moderate',
 'Apply before and during rainy season preventively'),

((SELECT id FROM diseases WHERE disease_key='pepper_bacterial_spot'),
 'Hot water seed treatment',        'physical',
 'Soak seeds in hot water to kill surface bacteria',
 'Soak seeds in water at 50°C for 25 minutes',
 'Hot water 50°C for 25 min',       'Once before planting',     'high',
 'Essential step when using saved seeds'),

-- Potato late blight organic
((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),
 'Bordeaux Mixture',                'botanical',
 'Traditional preventive treatment for late blight',
 'Prepare 0.5% Bordeaux mixture. Apply thoroughly.',
 '0.5-1% solution',                 'Every 10-14 days preventive', 'moderate',
 'Preventive ONLY. Once disease is established use chemical control.'),

((SELECT id FROM diseases WHERE disease_key='potato_late_blight'),
 'Resistant Varieties',             'resistant_variety',
 'Use blight-resistant potato varieties',
 'Choose: Kufri Jyoti, Kufri Bahar, Kufri Swarna',
 'At planting',                     'Once per season',      'high',
 'Best long-term management. Check local KVK for recommended varieties.');


-- ─── SEVERITY GUIDE ──────────────────────────────────────────
INSERT INTO severity_guide (disease_id, severity_level, visual_cues, affected_area_pct, yield_loss_est, urgency, action) VALUES

-- Tomato early blight
((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'), 'low',
 'Few small spots (< 5) on lower/older leaves only. Spots have concentric rings.',
 '< 10% leaf area on lower leaves', '0-5%',
 'Monitor every 3-4 days',
 'Apply organic neem oil spray. Remove infected leaves. Improve air circulation.'),

((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'), 'medium',
 'Multiple spots on lower and middle leaves. Some coalescence of spots. Yellowing around lesions.',
 '10-30% leaf area', '5-20%',
 'Act within 2-3 days',
 'Apply Mancozeb (2.0 g/ltr) every 7-10 days. Remove infected leaves. Avoid overhead irrigation.'),

((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'), 'high',
 'Widespread spots on lower and middle leaves. Lesions coalescing. Significant defoliation beginning.',
 '30-50% leaf area', '20-40%',
 'Act immediately within 24 hours',
 'Switch to systemic fungicide (Azoxystrobin). Apply every 5-7 days. Remove all visibly infected leaves.'),

((SELECT id FROM diseases WHERE disease_key='tomato_early_blight'), 'critical',
 'Severe defoliation. Most leaves affected including upper leaves. Stem lesions visible. Fruit may be infected.',
 '> 50% plant defoliated', '40-70%',
 'Emergency action required NOW',
 'Apply systemic + contact fungicide combo. Remove severely infected plants. Consider crop salvage if <30 days to harvest.'),

-- Tomato late blight
((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'), 'low',
 'A few water-soaked lesions on leaf edges. Lesions grey-green, not yet brown.',
 '< 5% leaf area on a few plants', '0-5%',
 'Act within 24 hours — disease spreads rapidly',
 'Apply Ridomil (Metalaxyl+Mancozeb) immediately. Alert neighboring farmers.'),

((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'), 'medium',
 'Brown lesions on multiple leaves. White sporulation visible on undersides in morning.',
 '10-25% of plants showing symptoms', '10-30%',
 'Emergency — spray within hours',
 'Apply Ridomil or Curzate M8 every 5-7 days. Remove and burn infected plant material.'),

((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'), 'high',
 'Widespread brown lesions. Stems also infected. Fruits showing brown rot. White mold visible.',
 '25-50% of crop affected', '30-60%',
 'Emergency crop may be lost in 1 week without treatment',
 'Apply every 4-5 days. Remove infected plants. Stop overhead irrigation immediately. Hill up soil.'),

((SELECT id FROM diseases WHERE disease_key='tomato_late_blight'), 'critical',
 'Most of crop collapsing. Black/brown stem lesions. Fruits rotting. Strong musty smell.',
 '> 50% crop destroyed', '> 60%',
 'Crop loss likely — damage control only',
 'Harvest any marketable fruits immediately. Uproot and burn remaining infected plants. Do NOT replant solanaceous crops for 2-3 seasons in same field.'),

-- Tomato spider mite
((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'), 'low',
 'Fine stippling/tiny yellow dots on a few leaves. Very fine webbing on 1-2 plants.',
 '< 10% plants', '0-5%',
 'Monitor and act within 3-4 days',
 'Water spray to dislodge mites. Apply neem oil. Maintain proper irrigation (mites love dry conditions).'),

((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'), 'medium',
 'Stippling visible on many leaves. Leaves turning bronze/yellow. Fine webbing on multiple plants.',
 '10-30% plants', '5-20%',
 'Act within 24-48 hours',
 'Apply Abamectin (0.4 ml/ltr) or Spiromesifen. Focus on leaf undersides. Repeat in 7-10 days.'),

((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'), 'high',
 'Severe bronzing and yellowing. Dense webbing covering leaves. Leaves drying and dropping.',
 '30-60% plants', '20-40%',
 'Act immediately',
 'Apply Abamectin at full rate. Alternate with Spiromesifen after 7 days. Remove heavily infested leaves.'),

((SELECT id FROM diseases WHERE disease_key='tomato_spider_mite'), 'critical',
 'Leaves shriveled and dropping. Thick webbing covering whole plants. Severe bronzing on all leaves.',
 '> 60% plants severely damaged', '40-70%',
 'Emergency action',
 'Apply Abamectin + Spiromesifen alternately every 4-5 days. Irrigation increase. Predatory mite release if available.');


-- ============================================================
--  USEFUL VIEWS FOR FRONTEND QUERIES
-- ============================================================

CREATE OR REPLACE VIEW v_disease_full AS
SELECT
    d.id            AS disease_id,
    d.disease_key,
    d.display_name  AS disease_name,
    d.symptoms,
    d.affected_parts,
    d.season,
    d.spread_risk,
    d.economic_impact,
    d.is_healthy,
    d.dataset_source,
    p.common_name   AS plant_name,
    p.plant_key,
    p.scientific    AS plant_scientific,
    pa.common_name  AS pathogen_name,
    pa.scientific_name AS pathogen_scientific,
    pa.type         AS pathogen_type,
    pa.spread_mode,
    pa.favourable_conditions
FROM diseases d
JOIN plants p   ON d.plant_id    = p.id
LEFT JOIN pathogens pa ON d.pathogen_id = pa.id;


CREATE OR REPLACE VIEW v_treatment_full AS
SELECT
    d.disease_key,
    d.display_name  AS disease_name,
    p.common_name   AS plant_name,
    pe.trade_name,
    pe.chemical_name,
    pe.pesticide_type,
    pe.mode_of_action,
    pe.formulation,
    pe.is_organic,
    pe.pre_harvest_interval_days,
    dpm.treatment_type,
    dpm.severity_level,
    dpm.dosage_amount,
    dpm.dosage_unit,
    dpm.spray_frequency,
    dpm.application_method,
    dpm.application_timing,
    dpm.protective_gear,
    dpm.notes
FROM disease_pesticide_map dpm
JOIN diseases  d  ON dpm.disease_id   = d.id
JOIN plants    p  ON d.plant_id       = p.id
JOIN pesticides pe ON dpm.pesticide_id = pe.id;


-- ============================================================
--  SAMPLE QUERIES (for your backend)
-- ============================================================

-- 1. Get full disease info by model prediction key
-- SELECT * FROM v_disease_full WHERE disease_key = 'tomato_early_blight';

-- 2. Get pesticides for a disease at a specific severity
-- SELECT * FROM v_treatment_full
-- WHERE disease_key = 'tomato_early_blight' AND severity_level = 'high'
-- ORDER BY treatment_type;

-- 3. Get organic alternatives only
-- SELECT * FROM v_treatment_full
-- WHERE disease_key = 'tomato_early_blight'
-- AND (treatment_type = 'organic_alt' OR is_organic = 1);

-- 4. Get severity guide for a disease
-- SELECT * FROM severity_guide sg
-- JOIN diseases d ON sg.disease_id = d.id
-- WHERE d.disease_key = 'tomato_early_blight'
-- ORDER BY FIELD(sg.severity_level, 'low','medium','high','critical');

-- 5. Log a detection
-- INSERT INTO detection_log (user_id, image_path, plant_id, disease_id, confidence_pct, severity_level, city)
-- VALUES (1, '/uploads/img123.jpg',
--         (SELECT id FROM plants WHERE plant_key='tomato'),
--         (SELECT id FROM diseases WHERE disease_key='tomato_early_blight'),
--         94.5, 'high', 'Chennai');
