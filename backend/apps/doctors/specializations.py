"""
Curated clinical specialization ontology for non-diagnostic triage and specialist matching.
Symptom keys align with DiseaseService.symptoms_list_processed (132 clinical symptoms).
"""

from typing import Dict, List, Any

SPECIALIZATIONS: List[Dict[str, Any]] = [
    {
        "name": "Cardiology",
        "description": (
            "Heart, blood vessels, chest pain, palpitations, hypertension, coronary artery care, "
            "arrhythmias, shortness of breath on exertion, lipid disorders, ECG, echocardiogram, troponin."
        ),
        "symptoms": [
            "chest pain", "fast heart rate", "palpitations", "breathlessness", "swollen legs",
            "prominent veins on calf", "sweating", "dizziness", "fatigue",
        ],
        "report_terms": [
            "ecg", "ekg", "echocardiogram", "echo", "troponin", "bnp", "nt-probnp",
            "ldl", "hdl", "triglycerides", "cholesterol", "hypertension", "blood pressure",
            "bp", "arrhythmia", "atrial fibrillation", "st segment", "ejection fraction", "coronary",
        ],
        "aliases": ["cardiologist", "cardiovascular", "cardiac", "heart specialist"],
    },
    {
        "name": "Dermatology",
        "description": (
            "Skin, hair, and nail disorders including rashes, itching, acne, eczema, psoriasis, "
            "fungal skin infections, blisters, pigmentation changes, and nail lesions."
        ),
        "symptoms": [
            "itching", "skin rash", "nodal skin eruptions", "red spots over body",
            "dischromic  patches", "pus filled pimples", "blackheads", "scurring",
            "skin peeling", "silver like dusting", "small dents in nails", "inflammatory nails",
            "blister", "red sore around nose", "yellow crust ooze", "brittle nails",
        ],
        "report_terms": [
            "biopsy", "dermatitis", "psoriasis", "eczema", "urticaria", "fungal", "koh",
            "erythema", "maculopapular", "pruritus", "lesion", "melanoma", "acne",
        ],
        "aliases": ["dermatologist", "skin specialist", "skin clinic"],
    },
    {
        "name": "Gastroenterology",
        "description": (
            "Digestive tract, stomach, liver, gallbladder, acid reflux, GERD, gastritis, ulcers, "
            "abdominal pain, nausea, vomiting, diarrhea, constipation, jaundice, and GI bleeding."
        ),
        "symptoms": [
            "stomach pain", "acidity", "ulcers on tongue", "vomiting", "indigestion",
            "nausea", "loss of appetite", "constipation", "abdominal pain", "diarrhoea",
            "yellowish skin", "yellowing of eyes", "acute liver failure", "swelling of stomach",
            "pain during bowel movements", "pain in anal region", "bloody stool",
            "irritation in anus", "passage of gases", "internal itching", "belly pain",
            "stomach bleeding", "distention of abdomen", "history of alcohol consumption",
        ],
        "report_terms": [
            "alt", "ast", "sgpt", "sgot", "bilirubin", "alkaline phosphatase", "alp",
            "albumin", "endoscopy", "colonoscopy", "ultrasound abdomen", "fatty liver",
            "h. pylori", "amylase", "lipase", "gerd", "gastritis", "hepatic", "liver function", "lft",
        ],
        "aliases": ["gastroenterologist", "hepatology", "gastro", "gi specialist"],
    },
    {
        "name": "Neurology",
        "description": (
            "Brain, spinal cord, nerves, migraines, headaches, vertigo, dizziness, numbness, "
            "limb weakness, speech changes, balance issues, seizures, and neuropathies."
        ),
        "symptoms": [
            "headache", "dizziness", "spinning movements", "loss of balance", "unsteadiness",
            "weakness in limbs", "weakness of one body side", "slurred speech",
            "altered sensorium", "lack of concentration", "visual disturbances", "coma",
            "stiff neck", "pain behind the eyes",
        ],
        "report_terms": [
            "mri brain", "ct head", "eeg", "emg", "nerve conduction", "ncs", "migraine",
            "neuropathy", "vertigo", "seizure", "ischemia", "cerebral", "radiculopathy",
        ],
        "aliases": ["neurologist", "neuro", "brain and nerve"],
    },
    {
        "name": "Orthopedics",
        "description": (
            "Bones, joints, spine, ligaments, back pain, neck pain, knee pain, hip pain, "
            "arthritis, stiffness, fractures, sprains, and mobility difficulties."
        ),
        "symptoms": [
            "back pain", "neck pain", "joint pain", "knee pain", "hip joint pain",
            "swelling joints", "movement stiffness", "painful walking", "muscle weakness",
            "muscle pain", "cramps", "muscle wasting",
        ],
        "report_terms": [
            "x-ray", "xray", "mri spine", "lumbar", "cervical", "disc", "herniation",
            "osteoarthritis", "bone density", "dexa", "fracture", "meniscus", "orthopaedic",
            "spondylosis", "vitamin d", "calcium",
        ],
        "aliases": ["orthopedic", "orthopaedic", "orthopedist", "spine", "bone and joint"],
    },
    {
        "name": "Pulmonology",
        "description": (
            "Lungs and respiratory tract: chronic cough, asthma, bronchitis, shortness of breath, "
            "sputum production, chest congestion, sleep apnea, and pulmonary infections."
        ),
        "symptoms": [
            "cough", "breathlessness", "phlegm", "mucoid sputum", "rusty sputum",
            "blood in sputum", "congestion", "chest pain", "high fever",
        ],
        "report_terms": [
            "spirometry", "pft", "fev1", "fvc", "spo2", "oxygen saturation", "chest x-ray",
            "cxr", "ct chest", "asthma", "copd", "bronchitis", "pneumonia", "pleural", "pulmonary",
        ],
        "aliases": ["pulmonologist", "respiratory", "chest physician", "lung specialist"],
    },
    {
        "name": "Endocrinology",
        "description": (
            "Hormones and metabolism: diabetes, blood sugar fluctuations, thyroid disorders, "
            "unexplained weight gain or loss, fatigue, excessive thirst/hunger, and polyuria."
        ),
        "symptoms": [
            "irregular sugar level", "weight gain", "weight loss", "enlarged thyroid",
            "excessive hunger", "increased appetite", "polyuria", "lethargy", "fatigue",
            "cold hands and feets", "mood swings", "restlessness", "sweating", "palpitations",
        ],
        "report_terms": [
            "hba1c", "a1c", "fasting glucose", "blood glucose", "ogtt", "insulin",
            "tsh", "t3", "t4", "free t4", "thyroid", "cortisol", "testosterone",
            "diabetes", "hypothyroidism", "hyperthyroidism", "lipid profile",
        ],
        "aliases": ["endocrinologist", "diabetes", "thyroid specialist", "diabetologist"],
    },
    {
        "name": "Nephrology",
        "description": (
            "Kidney function, electrolyte balance, chronic kidney disease, fluid retention, "
            "swelling, proteinuria, and blood pressure related to kidney health."
        ),
        "symptoms": [
            "swollen legs", "swollen extremeties", "puffy face and eyes", "fluid overload",
            "fluid overload.1", "dark urine", "yellow urine", "fatigue", "nausea",
        ],
        "report_terms": [
            "creatinine", "egfr", "bun", "urea", "uric acid", "proteinuria", "microalbumin",
            "renal", "kidney function", "kft", "rft", "electrolytes", "potassium", "sodium",
        ],
        "aliases": ["nephrologist", "kidney specialist", "renal"],
    },
    {
        "name": "Urology",
        "description": (
            "Urinary tract and male reproductive health: painful urination, frequent urination, "
            "urinary tract infections, bladder discomfort, and kidney stones."
        ),
        "symptoms": [
            "burning micturition", "spotting  urination", "bladder discomfort",
            "foul smell of urine", "continuous feel of urine", "polyuria", "dark urine",
        ],
        "report_terms": [
            "urinalysis", "urine routine", "urine culture", "psa", "kub", "renal calculi",
            "kidney stone", "hydronephrosis", "uti", "cystoscopy", "prostate",
        ],
        "aliases": ["urologist", "urinary", "urology clinic"],
    },
    {
        "name": "ENT / Otolaryngology",
        "description": (
            "Ear, nose, and throat: sinus pressure, nasal congestion, sore throat, tonsils, "
            "loss of smell, ear pain, tinnitus, and positional vertigo."
        ),
        "symptoms": [
            "throat irritation", "patches in throat", "sinus pressure", "runny nose",
            "congestion", "continuous sneezing", "loss of smell", "spinning movements",
        ],
        "report_terms": [
            "audiometry", "ent", "otolaryngology", "sinusitis", "ct paranasal", "tonsil",
            "otitis", "laryngoscopy", "rhinitis", "deviated septum", "tinnitus",
        ],
        "aliases": ["ent", "otolaryngologist", "ear nose throat", "ent specialist"],
    },
    {
        "name": "Ophthalmology",
        "description": (
            "Eye health and vision: blurred or distorted vision, eye redness, watering eyes, "
            "eye pain, glaucoma screening, and retinal evaluations."
        ),
        "symptoms": [
            "blurred and distorted vision", "redness of eyes", "watering from eyes",
            "pain behind the eyes", "visual disturbances", "sunken eyes",
        ],
        "report_terms": [
            "iop", "intraocular pressure", "oct", "fundus", "retina", "visual acuity",
            "glaucoma", "cataract", "refraction", "conjunctivitis", "slit lamp",
        ],
        "aliases": ["ophthalmologist", "eye specialist", "eye doctor", "optometry"],
    },
    {
        "name": "Psychiatry",
        "description": (
            "Mental health and emotional wellbeing: anxiety, depression, mood swings, "
            "irritability, sleep disturbances, stress, and concentration difficulties."
        ),
        "symptoms": [
            "anxiety", "depression", "mood swings", "irritability", "restlessness",
            "lack of concentration",
        ],
        "report_terms": [
            "phq-9", "gad-7", "insomnia", "panic", "depressive", "psychiatric", "bipolar",
            "adhd", "cognitive", "mental health",
        ],
        "aliases": ["psychiatrist", "mental health", "behavioral health", "psychology"],
    },
    {
        "name": "Obstetrics & Gynecology",
        "description": (
            "Women's reproductive health: menstrual irregularities, pelvic discomfort, "
            "prenatal care, PCOS, hormonal evaluation, and preventive screenings."
        ),
        "symptoms": [
            "abnormal menstruation", "belly pain", "abdominal pain", "weight gain", "fatigue",
        ],
        "report_terms": [
            "pap smear", "pelvic ultrasound", "hcg", "beta hcg", "progesterone", "estradiol",
            "fsh", "lh", "amh", "pcos", "ovarian", "uterine", "obstetric", "gynecology",
        ],
        "aliases": ["gynecologist", "gynaecologist", "obgyn", "ob/gyn", "obstetrician"],
    },
    {
        "name": "Rheumatology",
        "description": (
            "Autoimmune and systemic joint/connective tissue conditions: persistent joint swelling, "
            "morning stiffness, systemic inflammation, and multi-joint pain."
        ),
        "symptoms": [
            "joint pain", "swelling joints", "movement stiffness", "painful walking",
            "fatigue", "muscle pain", "mild fever",
        ],
        "report_terms": [
            "rf", "rheumatoid factor", "anti-ccp", "ana", "esr", "crp", "c-reactive protein",
            "hla-b27", "lupus", "rheumatoid", "autoimmune", "uric acid",
        ],
        "aliases": ["rheumatologist", "autoimmune", "arthritis specialist"],
    },
    {
        "name": "Hematology",
        "description": (
            "Blood and clotting disorders: anemia, unexplained bruising, abnormal blood counts, "
            "swollen lymph nodes, and bleeding evaluations."
        ),
        "symptoms": [
            "bruising", "fatigue", "swelled lymph nodes", "yellowish skin",
            "bloody stool", "dizziness",
        ],
        "report_terms": [
            "cbc", "hemoglobin", "hb", "hematocrit", "platelets", "wbc", "rbc", "mcv",
            "ferritin", "iron", "b12", "folate", "inr", "pt", "aptt", "anemia", "d-dimer",
        ],
        "aliases": ["hematologist", "haematologist", "blood specialist"],
    },
    {
        "name": "General Medicine",
        "description": (
            "Primary care and internal medicine for comprehensive evaluation of fever, infections, "
            "fatigue, preventive checkups, multi-system symptoms, and initial specialist triage."
        ),
        "symptoms": [
            "high fever", "mild fever", "chills", "shivering", "fatigue", "malaise",
            "lethargy", "dehydration", "headache", "cough", "nausea", "sweating",
            "swelled lymph nodes", "loss of appetite", "family history",
        ],
        "report_terms": [
            "cbc", "crp", "esr", "widal", "dengue", "malaria", "typhoid", "vital signs",
            "temperature", "comprehensive metabolic panel", "cmp", "bmp", "physical exam",
        ],
        "aliases": [
            "general physician", "internal medicine", "family medicine", "family practice",
            "general practice", "gp", "primary care", "physician",
        ],
    },
]

SPECIALIZATION_BY_NAME: Dict[str, Dict[str, Any]] = {
    spec["name"].lower(): spec for spec in SPECIALIZATIONS
}
