"""Plain-English names for common codes, written by us, so a bill without codes can be matched to candidate codes.

No AMA CPT descriptor and no CMS short descriptor is copied here (scripts/verify_v3_harness.py compares them all).
Each entry: code -> (revenue code family, our label, extra search words).
"""
PLAIN = {
    "99281": ("0450", "emergency visit, level 1 (lowest)", "er room facility"), "99282": ("0450", "emergency visit, level 2", "er room facility"),
    "99283": ("0450", "emergency visit, level 3", "er room facility"), "99284": ("0450", "emergency visit, level 4", "er room facility"),
    "99285": ("0450", "emergency visit, level 5 (highest)", "er room facility"),
    "99212": ("0510", "office visit, known patient, level 2", "clinic established"), "99213": ("0510", "office visit, known patient, level 3", "clinic established"),
    "99214": ("0510", "office visit, known patient, level 4", "clinic established"), "99215": ("0510", "office visit, known patient, level 5", "clinic established"),
    "99222": ("0987", "hospital care, first day, level 2", "admission inpatient hospitalist"),
    "G0463": ("0510", "hospital clinic visit, facility charge", "outpatient"), "G0378": ("0762", "hospital observation, each hour", "obs stay"),
    "73610": ("0320", "x-ray of the ankle, 3 or more pictures", "complete foot"), "73600": ("0320", "x-ray of the ankle, 2 pictures", ""),
    "73562": ("0320", "x-ray of the knee, 3 pictures", ""), "73560": ("0320", "x-ray of the knee, 1 or 2 pictures", ""),
    "73110": ("0320", "x-ray of the wrist, 3 or more pictures", "complete"), "72100": ("0320", "x-ray of the lower back, 2 or 3 pictures", "spine lumbar"),
    "71046": ("0324", "x-ray of the chest, 2 pictures", "front side"), "71045": ("0324", "x-ray of the chest, 1 picture", "single"),
    "70450": ("0351", "CT scan of the head without contrast dye", "brain no"), "74177": ("0352", "CT scan of the belly and pelvis with contrast dye", "abdomen abd"),
    "74176": ("0352", "CT scan of the belly and pelvis without contrast dye", "abdomen abd no"), "71275": ("0352", "CT scan of the chest blood vessels", "angio angiogram"),
    "70496": ("0351", "CT scan of the head blood vessels", "angio angiogram"), "70498": ("0350", "CT scan of the neck blood vessels", "angio angiogram"),
    "70551": ("0611", "MRI scan of the brain without contrast dye", "head no"), "70552": ("0611", "MRI scan of the brain with contrast dye", "head"),
    "70553": ("0611", "MRI scan of the brain, first without and then with contrast dye", "head w wo"), "72148": ("0612", "MRI scan of the lower back without contrast dye", "spine lumbar no"),
    "76700": ("0402", "ultrasound of the whole belly", "abdomen complete us sonogram"), "76705": ("0402", "ultrasound of part of the belly", "abdomen limited us sonogram"),
    "76856": ("0402", "ultrasound of the pelvis, full study", "complete us sonogram"), "76942": ("0402", "ultrasound used to guide a needle", "us guidance placement"),
    "93306": ("0480", "heart ultrasound, full study with doppler", "echo echocardiogram us"),
    "93000": ("0730", "heart tracing with the doctor's reading", "ekg ecg complete"), "93005": ("0730", "heart tracing only, no reading", "ekg ecg"),
    "93010": ("0985", "reading of a heart tracing only", "ekg ecg read report"), "94760": ("0460", "oxygen level by finger sensor, one check", "pulse oximetry spot"),
    "80053": ("0301", "full metabolic blood panel", "comprehensive cmp chemistry"), "80048": ("0301", "basic metabolic blood panel", "bmp chemistry"),
    "80076": ("0301", "liver blood panel", "hepatic function"), "84484": ("0301", "heart damage blood test", "troponin"), "84703": ("0301", "pregnancy blood test, yes or no", "hcg qual serum"),
    "85025": ("0305", "blood count with automatic white cell breakdown", "cbc diff hemogram"), "85027": ("0305", "blood count without white cell breakdown", "cbc no diff hemogram"),
    "36415": ("0300", "blood draw from a vein", "venipuncture"), "82962": ("0300", "finger-stick blood sugar", "glucose fingerstick"),
    "81003": ("0307", "machine urine test, no microscope", "urinalysis ua auto strip"), "87880": ("0306", "rapid strep throat test", "strep a"), "87804": ("0306", "rapid flu test", "influenza"),
    "88305": ("0310", "lab exam of a tissue sample, middle level", "pathology biopsy surg path"),
    "96374": ("0260", "first drug pushed into an IV", "injection single initial"), "96375": ("0260", "each extra new drug pushed into an IV", "injection addl additional"),
    "96372": ("0260", "shot under the skin or into a muscle", "injection im subq"), "96360": ("0260", "IV fluids, first hour", "hydration"), "96361": ("0260", "IV fluids, each extra hour", "hydration addl"),
    "96365": ("0260", "medicine dripped through an IV, first hour", "infusion"),
    "12001": ("0450", "simple stitches on body or limbs, up to 2.5 cm", "laceration lac repair suture"), "12002": ("0450", "simple stitches on body or limbs, 2.6 to 7.5 cm", "laceration lac repair suture"),
    "12011": ("0450", "simple stitches on the face, up to 2.5 cm", "laceration lac repair suture"), "29125": ("0450", "putting on a short arm splint", "forearm apply"),
    "69200": ("0450", "taking an object out of the ear", "remove foreign body"), "11102": ("0510", "skin sample by shaving, first spot", "biopsy bx tangential lesion"),
    "17000": ("0510", "freezing or destroying the first precancer spot", "freeze destruct premalig lesion"), "11300": ("0510", "shaving off a small skin spot on body or limbs", "lesion"),
    "11400": ("0510", "cutting out a small harmless skin growth on body or limbs", "excise benign lesion mole"), "20610": ("0761", "needle into a large joint, no ultrasound", "aspirate inject knee shoulder injection"),
    "64483": ("0360", "steroid shot near a lower back nerve, one level", "epidural spine lumbar injection inj"),
    "45378": ("0750", "colon scope, look only", "colonoscopy diagnostic exam"), "45380": ("0750", "colon scope with tissue samples", "colonoscopy biopsy"),
    "45385": ("0750", "colon scope with a polyp cut off by wire loop", "colonoscopy snare removal"), "43235": ("0750", "stomach scope, look only", "egd upper gi endoscopy diagnostic endo"),
    "43239": ("0750", "stomach scope with tissue samples", "egd upper gi endoscopy biopsy endo"), "29881": ("0360", "knee scope with trimming of one meniscus", "arthroscopy"),
    "95810": ("0740", "overnight sleep study in a lab with a technician", "polysomnography"), "95806": ("0740", "home sleep study with nobody watching", "unattended"),
    "97110": ("0420", "physical therapy exercises, each 15 minutes", "pt therapeutic exercise"), "97161": ("0424", "first physical therapy evaluation, simple", "pt eval low"),
    "J1885": ("0636", "ketorolac pain shot, per 15 mg", "toradol injection inj"), "J2405": ("0636", "ondansetron nausea shot, per 1 mg", "zofran injection inj"),
    "J1100": ("0636", "dexamethasone steroid shot, per 1 mg", "injection inj"), "J7030": ("0258", "salt water IV bag, 1000 ml", "normal saline"),
    "J0716": ("0636", "scorpion antivenom, per vial", "anascorp"),
}
# Department names for the first three digits of a revenue code, in our own words.
REVENUE = {"025": "pharmacy", "026": "IV therapy", "027": "supplies", "030": "laboratory", "031": "tissue lab", "032": "x-ray", "035": "CT scan", "036": "operating room", "037": "anesthesia",
           "040": "other imaging, such as ultrasound", "042": "physical therapy", "045": "emergency room", "046": "lung function", "048": "heart tests", "051": "clinic", "061": "MRI", "063": "drugs with a code",
           "071": "recovery room", "073": "heart tracing", "074": "brain wave and sleep tests", "075": "stomach and bowel scopes", "076": "treatment or observation room", "097": "doctor fee on a hospital bill", "098": "doctor fee on a hospital bill"}
SYNONYMS = {"xr": "xray", "x": "", "ray": "xray", "rays": "xray", "abd": "belly", "abdomen": "belly", "us": "ultrasound", "sonogram": "ultrasound", "ekg": "ekg", "ecg": "ekg", "pnl": "panel", "lvl": "level", "inj": "injection",
            "brain": "head", "tomography": "ct", "sutures": "suture", "stitches": "suture", "venipuncture": "draw", "exercises": "exercise", "er": "emergency", "ed": "emergency", "visits": "visit", "labs": "lab",
            "cardiac": "heart", "w": "with", "wo": "without", "no": "without", "views": "pictures", "view": "pictures", "picture": "pictures", "addl": "extra", "additional": "extra", "ea": "each", "hr": "hour", "hrs": "hour"}
STOP = {"", "hc", "the", "of", "a", "an", "and", "or", "for", "per", "to", "in", "on", "by", "one", "charge", "hospital", "outpatient", "dye", "1", "test", "scan", "study", "into", "small", "first"}
