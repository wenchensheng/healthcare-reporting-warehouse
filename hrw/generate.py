"""Seeded generator for the synthetic Clarity-like source layer (SQLite).

Every value is invented. There are no names, addresses, phone numbers, or record numbers
of real people. A fixed seed makes every run identical, so README numbers are reproducible.

A few data-quality defects are planted on purpose so the ETL has something to catch:
  * 6 encounters copied twice (exact duplicates)
  * 4 encounters whose end time is before their start time
  * 5 appointments that point at a provider id missing from src_provider
  * 7 charge transactions with a NULL amount
  * 2 patient-history rows copied twice
"""
from __future__ import annotations

import math
import random
import sqlite3
from datetime import date, datetime, timedelta

from . import SOURCE_DB, SQL

SEED = 20240101
START = date(2024, 1, 1)
END = date(2025, 12, 31)
SNAPSHOT = END  # billing activity after this date has not happened yet
N_PATIENTS = 5000

DEPARTMENTS = [
    # id, name, specialty, setting, campus, beds
    ("D100", "Harbor Point Primary Care", "Primary Care", "Clinic", "Harbor Point", None),
    ("D110", "Maple Street Family Medicine", "Primary Care", "Clinic", "Maple Street", None),
    ("D120", "Lakeside Internal Medicine", "Primary Care", "Clinic", "Lakeside", None),
    ("D200", "Heart & Vascular Clinic", "Cardiology", "Clinic", "Bayside Main", None),
    ("D210", "Behavioral Health Clinic", "Behavioral Health", "Clinic", "Bayside Main", None),
    ("D220", "Diabetes & Endocrine Clinic", "Endocrinology", "Clinic", "Bayside Main", None),
    ("D300", "Emergency Department", "Emergency Medicine", "Emergency", "Bayside Main", None),
    ("D400", "Medical-Surgical Unit 4 West", "Hospital Medicine", "Inpatient Unit", "Bayside Main", 9),
    ("D410", "Cardiac Step-Down Unit", "Cardiology", "Inpatient Unit", "Bayside Main", 6),
    ("D420", "Intensive Care Unit", "Critical Care", "Inpatient Unit", "Bayside Main", 4),
]

PAYERS = [
    ("PY01", "Medicare Fee-for-Service", "Medicare"),
    ("PY02", "Medicare Advantage - Cedar Plan", "Medicare"),
    ("PY03", "Medicaid Managed Care - Dogwood", "Medicaid"),
    ("PY04", "Commercial - Alder PPO", "Commercial"),
    ("PY05", "Commercial - Birch HMO", "Commercial"),
    ("PY06", "Self-Pay", "Self-Pay"),
]

DENIAL_REASONS = [
    ("DR01", "Prior authorization missing", "Front end"),
    ("DR02", "Coverage not active on date of service", "Front end"),
    ("DR03", "Medical necessity not supported", "Clinical"),
    ("DR04", "Coding or modifier error", "Coding"),
    ("DR05", "Timely filing limit exceeded", "Administrative"),
    ("DR06", "Duplicate claim", "Administrative"),
    ("DR07", "Service not covered for this visit type", "Coding"),
]

DX = {
    # code: (name, group)
    "I10": ("Essential hypertension", "Circulatory"),
    "E11.9": ("Type 2 diabetes without complications", "Endocrine"),
    "E11.65": ("Type 2 diabetes with hyperglycemia", "Endocrine"),
    "E78.5": ("Hyperlipidemia, unspecified", "Endocrine"),
    "E03.9": ("Hypothyroidism, unspecified", "Endocrine"),
    "Z00.00": ("Adult general medical exam", "Preventive"),
    "J06.9": ("Acute upper respiratory infection", "Respiratory"),
    "M54.50": ("Low back pain, unspecified", "Musculoskeletal"),
    "I50.9": ("Heart failure, unspecified", "Circulatory"),
    "I48.91": ("Atrial fibrillation, unspecified", "Circulatory"),
    "I25.10": ("Coronary artery disease", "Circulatory"),
    "F32.9": ("Major depressive disorder, single episode", "Behavioral"),
    "F41.1": ("Generalized anxiety disorder", "Behavioral"),
    "J18.9": ("Pneumonia, unspecified organism", "Respiratory"),
    "A41.9": ("Sepsis, unspecified organism", "Infectious"),
    "N17.9": ("Acute kidney failure, unspecified", "Renal"),
    "J44.1": ("COPD with acute exacerbation", "Respiratory"),
    "I21.4": ("Non-ST elevation myocardial infarction", "Circulatory"),
    "K35.80": ("Acute appendicitis, unspecified", "Digestive"),
    "R07.9": ("Chest pain, unspecified", "Symptoms"),
    "R10.9": ("Abdominal pain, unspecified", "Symptoms"),
    "S93.401A": ("Ankle sprain, initial encounter", "Injury"),
    "N39.0": ("Urinary tract infection", "Renal"),
    "R51.9": ("Headache, unspecified", "Symptoms"),
}

DEPT_DX = {
    "Primary Care": [("I10", 22), ("E11.9", 14), ("E78.5", 12), ("Z00.00", 16), ("J06.9", 12), ("M54.50", 10), ("F41.1", 5), ("E03.9", 4)],
    "Cardiology": [("I50.9", 30), ("I48.91", 25), ("I25.10", 30), ("I10", 15)],
    "Behavioral Health": [("F32.9", 55), ("F41.1", 45)],
    "Endocrinology": [("E11.65", 45), ("E11.9", 25), ("E03.9", 20), ("E78.5", 10)],
}
ED_DX = [("R07.9", 18), ("R10.9", 17), ("S93.401A", 12), ("J06.9", 12), ("N39.0", 10), ("R51.9", 10), ("J18.9", 6), ("I50.9", 5), ("J44.1", 5), ("A41.9", 3)]
IP_DX = [("I50.9", 18), ("J18.9", 15), ("A41.9", 14), ("N17.9", 10), ("J44.1", 12), ("I21.4", 9), ("K35.80", 8), ("E11.65", 6), ("I48.91", 8)]

# CPT-style codes with synthetic RVU-like work weights and list charges.
EM_NEW = [("99203", 1.6, 210), ("99204", 2.6, 320), ("99205", 3.5, 430)]
EM_RET = [("99212", 0.7, 110), ("99213", 1.3, 160), ("99214", 1.92, 240), ("99215", 2.8, 330)]
ED_LEVEL = [("99283", 1.6, 650), ("99284", 2.74, 1150), ("99285", 4.0, 1900)]
LABS = ["Basic metabolic panel", "Complete blood count", "Hemoglobin A1c", "Lipid panel", "TSH", "Urinalysis", "Troponin"]
IMAGING = ["Chest X-ray", "CT abdomen/pelvis", "Echocardiogram", "Ankle X-ray", "CT head"]
MEDS = ["Furosemide IV", "Ceftriaxone IV", "Insulin sliding scale", "Albuterol nebulizer", "Ondansetron"]

# Payer behavior: denial base rate, allowed ratio, patient share, payment lag (lo, hi) days
PAYER_BEHAVIOR = {
    "PY01": (0.045, 0.34, 0.20, (14, 30)),
    "PY02": (0.105, 0.37, 0.15, (20, 45)),
    "PY03": (0.125, 0.27, 0.00, (30, 75)),
    "PY04": (0.075, 0.58, 0.15, (18, 40)),
    "PY05": (0.140, 0.52, 0.15, (25, 55)),
}


def wchoice(rng: random.Random, pairs):
    items, weights = zip(*pairs)
    return rng.choices(items, weights=weights, k=1)[0]


def fmt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def rand_day(rng: random.Random, lo: date = START, hi: date = END) -> date:
    return lo + timedelta(days=rng.randrange((hi - lo).days + 1))


def weekday_on_or_after(d: date) -> date:
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


class Builder:
    def __init__(self, seed: int = SEED):
        self.rng = random.Random(seed)
        self.rows: dict[str, list[tuple]] = {k: [] for k in (
            "src_department", "src_provider", "src_payer", "src_patient", "src_patient_history",
            "src_encounter", "src_appointment", "src_diagnosis_code", "src_encounter_dx",
            "src_order", "src_denial_reason", "src_billing_account", "src_billing_txn")}
        self.n = {"enc": 0, "appt": 0, "order": 0, "acct": 0, "txn": 0}
        self.patients: dict[str, dict] = {}
        self.providers: dict[str, list[str]] = {}

    # ---------- ids ----------
    def next_id(self, kind: str, prefix: str, width: int = 7) -> str:
        self.n[kind] += 1
        return f"{prefix}{self.n[kind]:0{width}d}"

    # ---------- reference tables ----------
    def reference(self):
        r = self.rows
        r["src_department"] = list(DEPARTMENTS)
        r["src_payer"] = list(PAYERS)
        r["src_denial_reason"] = list(DENIAL_REASONS)
        r["src_diagnosis_code"] = [(c, n, g) for c, (n, g) in DX.items()]
        staffing = {"D100": 6, "D110": 5, "D120": 5, "D200": 4, "D210": 5, "D220": 3, "D300": 7, "D400": 6, "D410": 2, "D420": 3}
        surnames = ["Abara", "Brennan", "Castillo", "Dorsey", "Eklund", "Farouk", "Galloway", "Hsu", "Ibarra", "Jansen",
                    "Kowalski", "Lindqvist", "Moreau", "Nakamura", "Okafor", "Petrov", "Quinlan", "Rasmussen", "Sato",
                    "Thorne", "Underwood", "Vasquez", "Whitlock", "Xavier", "Yilmaz", "Zielinski", "Ashby", "Bellamy",
                    "Cordero", "Delacroix", "Esposito", "Fairbanks", "Gunnarsson", "Holloway", "Iverson", "Jaramillo",
                    "Kincaid", "Laurent", "Mbeki", "Navarro", "Oyelaran", "Pellegrini", "Quist", "Rourke", "Sundberg", "Tavares"]
        self.rng.shuffle(surnames)
        pid = 100
        for dept in DEPARTMENTS:
            did, _, spec, setting, *_ = dept
            self.providers[did] = []
            for i in range(staffing[did]):
                pid += 1
                if spec == "Behavioral Health":
                    ptype = self.rng.choice(["MD", "NP", "LCSW", "LCSW"])
                elif setting == "Clinic":
                    ptype = wchoice(self.rng, [("MD", 6), ("DO", 2), ("NP", 2), ("PA", 1)])
                else:
                    ptype = wchoice(self.rng, [("MD", 7), ("DO", 2), ("PA", 1)])
                fte = self.rng.choice([1.0, 1.0, 1.0, 0.9, 0.8, 0.6])
                name = f"{surnames.pop()}, {self.rng.choice('ABCDEFGHJKLMNPRSTW')}. ({ptype})"
                prov = f"P{pid:04d}"
                self.rows["src_provider"].append((prov, name, ptype, spec, did, fte))
                self.providers[did].extend([prov] * int(fte * 10))

    # ---------- patients with change history (SCD2 feed) ----------
    def patients_and_history(self):
        rng = self.rng
        for i in range(1, N_PATIENTS + 1):
            pat = f"Z{i:06d}"
            age = int(min(97, max(0, rng.choice([rng.gauss(45, 18), rng.gauss(72, 9)]) if rng.random() < 0.9 else rng.uniform(1, 17))))
            birth = date(2024 - age, 1, 1) + timedelta(days=rng.randrange(365))
            sex = rng.choice("FM") if rng.random() > 0.004 else "X"
            region = wchoice(rng, [("Urban", 55), ("Suburban", 30), ("Rural", 15)])
            if age >= 65:
                payer = wchoice(rng, [("PY01", 55), ("PY02", 40), ("PY03", 5)])
            else:
                payer = wchoice(rng, [("PY04", 34), ("PY05", 26), ("PY03", 31), ("PY06", 9)])
            reg = date(2023, 1, 1) + timedelta(days=rng.randrange(365))
            hist = [(pat, reg.isoformat(), region, payer, "Registration")]
            if rng.random() < 0.16:  # one change during the study window
                when = rand_day(rng, date(2024, 2, 1), date(2025, 11, 30))
                if rng.random() < 0.6:
                    if age >= 63:
                        new_payer = "PY02" if payer == "PY01" else "PY01"
                    else:
                        new_payer = rng.choice([p for p in ("PY03", "PY04", "PY05", "PY06") if p != payer])
                    hist.append((pat, when.isoformat(), region, new_payer, "Coverage change"))
                    payer = new_payer
                else:
                    new_region = rng.choice([x for x in ("Urban", "Suburban", "Rural") if x != region])
                    hist.append((pat, when.isoformat(), new_region, payer, "Address change"))
                    region = new_region
            self.rows["src_patient_history"].extend(hist)
            self.rows["src_patient"].append((pat, birth.isoformat(), sex, region, payer, reg.isoformat()))
            hf = rng.random() < (0.16 if age >= 65 else 0.03)
            self.patients[pat] = {
                "age": age, "hist": hist, "hf": hf,
                "dm": rng.random() < (0.25 if age >= 45 else 0.06),
                "bh": rng.random() < 0.17,
                "pcp_dept": wchoice(rng, [("D100", 40), ("D110", 32), ("D120", 28)]),
            }

    def payer_on(self, pat: str, d: date) -> str:
        payer = None
        for _, eff, _, p, _ in self.patients[pat]["hist"]:
            if eff <= d.isoformat():
                payer = p
        return payer or self.patients[pat]["hist"][0][3]

    # ---------- clinical activity ----------
    def add_dx(self, enc: str, primary: str, pool):
        self.rows["src_encounter_dx"].append((enc, 1, primary))
        seq = 1
        for _ in range(self.rng.choice([0, 0, 1, 1, 2])):
            code = wchoice(self.rng, pool)
            if code != primary:
                seq += 1
                self.rows["src_encounter_dx"].append((enc, seq, code))

    def add_orders(self, enc: str, when: datetime, setting: str):
        rng = self.rng
        n_lab = {"Outpatient": rng.random() < 0.4, "Virtual": rng.random() < 0.12, "Emergency": rng.randint(1, 3), "Inpatient": rng.randint(3, 8)}[setting]
        n_img = {"Outpatient": rng.random() < 0.07, "Virtual": 0, "Emergency": rng.random() < 0.45, "Inpatient": rng.randint(0, 2)}[setting]
        n_med = {"Outpatient": 0, "Virtual": 0, "Emergency": rng.random() < 0.5, "Inpatient": rng.randint(2, 6)}[setting]
        for kind, n, pool in (("Lab", n_lab, LABS), ("Imaging", n_img, IMAGING), ("Medication", n_med, MEDS)):
            for _ in range(int(n)):
                oid = self.next_id("order", "O", 8)
                status = "Completed" if rng.random() > 0.03 else "Cancelled"
                self.rows["src_order"].append((oid, enc, kind, rng.choice(pool), fmt(when + timedelta(minutes=rng.randint(5, 240))), status))

    def appointments(self):
        rng = self.rng
        lead_mean = {"D100": 11, "D110": 13, "D120": 24, "D200": 26, "D210": 17, "D220": 31}
        virt = {"D100": 0.15, "D110": 0.14, "D120": 0.10, "D200": 0.07, "D210": 0.46, "D220": 0.13}
        dept_spec = {d[0]: d[2] for d in DEPARTMENTS}
        for pat, p in self.patients.items():
            rate = 2.2 + (1.5 if p["age"] >= 65 else 0) + (1.5 if p["dm"] else 0) + (1.0 if p["hf"] else 0)
            n = sum(1 for _ in range(int(rate * 2 * 3)) if rng.random() < 1 / 3)  # ~Binomial, mean 2*rate
            for _ in range(n):
                opts = [(p["pcp_dept"], 60)]
                if p["hf"] or p["age"] >= 70:
                    opts.append(("D200", 22))
                if p["bh"]:
                    opts.append(("D210", 28))
                if p["dm"]:
                    opts.append(("D220", 18))
                dept = wchoice(rng, opts)
                appt_day = weekday_on_or_after(rand_day(rng))
                if appt_day > END:
                    continue
                r = rng.random()
                modality = "video" if r < virt[dept] else ("audio" if r < virt[dept] + 0.035 + (0.04 if self.region_on(pat, appt_day) == "Rural" else 0) else "in_person")
                visit_type = "New" if rng.random() < 0.2 else "Return"
                mean = lead_mean[dept] * (0.3 if modality != "in_person" else 1.0) * (1.25 if visit_type == "New" else 1.0)
                lead = min(120, int(rng.expovariate(1 / mean)))
                appt_dt = datetime.combine(appt_day, datetime.min.time()) + timedelta(hours=8, minutes=20 * rng.randrange(25))
                booked = appt_dt - timedelta(days=lead, hours=rng.randint(1, 8))
                payer = self.payer_on(pat, appt_day)
                p_ns = 0.07 + 0.0022 * min(lead, 60) + (0.07 if payer == "PY03" else 0) + (0.05 if payer == "PY06" else 0) \
                    + (0.035 if p["age"] < 30 else 0) - (0.05 if modality != "in_person" else 0) + (0.02 if dept == "D120" else 0)
                s = rng.random()
                status = "Cancelled" if s < 0.08 else ("No Show" if s < 0.08 + max(0.01, p_ns) else "Completed")
                prov = rng.choice(self.providers[dept])
                appt = self.next_id("appt", "A", 7)
                self.rows["src_appointment"].append((appt, pat, prov, dept, fmt(booked), fmt(appt_dt), visit_type, modality, status))
                if status != "Completed":
                    continue
                enc = self.next_id("enc", "E", 8)
                etype = "Outpatient" if modality == "in_person" else "Virtual"
                dur = rng.randint(15, 45)
                self.rows["src_encounter"].append((enc, pat, etype, modality, dept, prov, payer, fmt(appt_dt), fmt(appt_dt + timedelta(minutes=dur)), None, "Discharged", None, appt))
                pool = DEPT_DX[dept_spec[dept]]
                self.add_dx(enc, wchoice(rng, pool), pool)
                self.add_orders(enc, appt_dt, etype)
                code, rvu, charge = rng.choice(EM_NEW) if visit_type == "New" else wchoice(rng, [(x, w) for x, w in zip(EM_RET, (5, 50, 38, 7))])
                self.bill(enc, pat, payer, appt_dt, "Outpatient" if etype == "Outpatient" else "Virtual", [(code, rvu, charge, prov)], modality=modality)

    def region_on(self, pat: str, d: date) -> str:
        region = None
        for _, eff, reg, _, _ in self.patients[pat]["hist"]:
            if eff <= d.isoformat():
                region = reg
        return region or self.patients[pat]["hist"][0][2]

    def ed_visit(self, pat: str, arrive: datetime, force_admit: bool = False):
        rng, p = self.rng, self.patients[pat]
        enc = self.next_id("enc", "E", 8)
        payer = self.payer_on(pat, arrive.date())
        winter = arrive.month in (12, 1, 2)
        p_admit = 0.12 + (0.12 if p["age"] >= 65 else 0) + (0.12 if p["hf"] else 0)
        lwbs = (not force_admit) and rng.random() < 0.025
        admit = force_admit or (not lwbs and rng.random() < p_admit)
        if lwbs:
            hours, disp = rng.uniform(0.5, 3.0), "Left Without Being Seen"
        elif admit:
            hours, disp = rng.lognormvariate(math.log(7.2 if not winter else 9.0), 0.35), "Admitted"
        else:
            hours, disp = rng.lognormvariate(math.log(3.7 if not winter else 4.4), 0.4), "Discharged"
        depart = arrive + timedelta(minutes=int(hours * 60))
        prov = rng.choice(self.providers["D300"])
        self.rows["src_encounter"].append((enc, pat, "Emergency", "in_person", "D300", prov, payer, fmt(arrive), fmt(depart), None, disp, None, None))
        pool = [(c, w) for c, w in ED_DX] + ([("I50.9", 20)] if p["hf"] else [])
        self.add_dx(enc, wchoice(rng, pool), ED_DX)
        if lwbs:
            return enc, disp, depart
        self.add_orders(enc, arrive, "Emergency")
        level = wchoice(rng, [(ED_LEVEL[0], 3), (ED_LEVEL[1], 5), (ED_LEVEL[2], 6 if admit else 2)])
        self.bill(enc, pat, payer, depart, "Emergency", [(level[0], level[1], level[2], prov)])
        if admit:
            self.inpatient(pat, depart, "ED", enc)
        return enc, disp, depart

    def inpatient(self, pat: str, admit_dt: datetime, source: str, ed_enc: str | None = None, depth: int = 0):
        rng, p = self.rng, self.patients[pat]
        if admit_dt.date() > END:
            return
        enc = self.next_id("enc", "E", 8)
        payer = self.payer_on(pat, admit_dt.date())
        primary = wchoice(rng, IP_DX + ([("I50.9", 60)] if p["hf"] else []))
        if primary in ("I50.9", "I21.4", "I48.91"):
            unit = "D410" if rng.random() < 0.7 else "D420"
        elif primary == "A41.9":
            unit = "D420" if rng.random() < 0.45 else "D400"
        else:
            unit = "D400" if rng.random() < 0.92 else "D420"
        los_days = max(1, round(rng.lognormvariate(math.log(4.6 if primary == "I50.9" else 3.6), 0.5)))
        discharge = (admit_dt + timedelta(days=los_days)).replace(hour=rng.randint(10, 17), minute=rng.randrange(60))
        if discharge > datetime(2025, 12, 31, 23, 0):
            discharge = None  # still in house at the end of the extract
        disp = wchoice(rng, [("Home", 66), ("Home Health", 13), ("Skilled Nursing Facility", 13), ("Expired", 2), ("Transferred Out", 2), ("Left Against Medical Advice", 2)]) if discharge else None
        attending = rng.choice(self.providers["D400"] if unit != "D420" else self.providers["D420"])
        self.rows["src_encounter"].append((enc, pat, "Inpatient", "in_person", unit, attending, payer, fmt(admit_dt), fmt(discharge) if discharge else None, source, disp, ed_enc, None))
        self.add_dx(enc, primary, IP_DX)
        self.add_orders(enc, admit_dt, "Inpatient")
        if discharge is None:
            return
        rb = {"D400": 3100, "D410": 3900, "D420": 7400}[unit]
        lines = [("99223", 3.5, 520, attending), ("ROOM-" + unit, 0.0, rb * los_days, None), ("99239", 1.9, 290, attending)]
        self.bill(enc, pat, payer, discharge, "Inpatient", lines, elective=(source == "Elective"))
        # readmission risk
        if disp in ("Expired", "Transferred Out") or depth >= 2:
            return
        p_readmit = 0.085 + (0.11 if primary == "I50.9" else 0) + (0.03 if payer in ("PY01", "PY02") else 0) \
            + (0.04 if disp == "Skilled Nursing Facility" else 0) + (0.06 if disp == "Left Against Medical Advice" else 0)
        if rng.random() < p_readmit:
            gap = 1 + int(rng.betavariate(1.2, 2.6) * 29)
            arrive = discharge + timedelta(days=gap, hours=rng.randint(0, 12))
            if arrive.date() <= END:
                if rng.random() < 0.8:
                    self.ed_visit_readmit(pat, arrive, depth + 1)
                else:
                    self.inpatient(pat, arrive, "Direct", None, depth + 1)

    def ed_visit_readmit(self, pat: str, arrive: datetime, depth: int):
        # same as an ED visit, but the patient is always admitted
        rng = self.rng
        enc = self.next_id("enc", "E", 8)
        payer = self.payer_on(pat, arrive.date())
        hours = rng.lognormvariate(math.log(7.5), 0.35)
        depart = arrive + timedelta(minutes=int(hours * 60))
        prov = rng.choice(self.providers["D300"])
        self.rows["src_encounter"].append((enc, pat, "Emergency", "in_person", "D300", prov, payer, fmt(arrive), fmt(depart), None, "Admitted", None, None))
        self.add_dx(enc, wchoice(rng, ED_DX), ED_DX)
        self.add_orders(enc, arrive, "Emergency")
        self.bill(enc, pat, payer, depart, "Emergency", [(ED_LEVEL[2][0], ED_LEVEL[2][1], ED_LEVEL[2][2], prov)])
        self.inpatient(pat, depart, "ED", enc, depth)

    def acute_care(self):
        rng = self.rng
        for pat, p in self.patients.items():
            ed_rate = 0.16 + (0.18 if p["age"] >= 65 else 0) + (0.35 if p["hf"] else 0) + (0.05 if p["age"] < 30 else 0)
            for _ in range(sum(1 for _ in range(24) if rng.random() < ed_rate * 4.4 / 24)):
                day = rand_day(rng)
                hour = wchoice(rng, [(h, w) for h, w in zip(range(24), [2, 2, 1, 1, 1, 2, 3, 5, 7, 8, 9, 9, 9, 9, 8, 8, 8, 8, 7, 6, 5, 4, 3, 2])])
                self.ed_visit(pat, datetime.combine(day, datetime.min.time()) + timedelta(hours=hour, minutes=rng.randrange(60)))
            if rng.random() < (0.10 if p["age"] >= 55 else 0.03):  # elective / direct admission
                day = weekday_on_or_after(rand_day(rng))
                self.inpatient(pat, datetime.combine(day, datetime.min.time()) + timedelta(hours=7, minutes=30), wchoice(rng, [("Elective", 3), ("Direct", 2)]))

    # ---------- billing ----------
    def txn(self, acct, ttype, when: date, amount, code=None, rvu=None, prov=None, reason=None, payer=None):
        if when > SNAPSHOT:
            return
        tid = self.next_id("txn", "T", 8)
        self.rows["src_billing_txn"].append((tid, acct, ttype, when.isoformat(), None if amount is None else round(amount, 2), code, rvu, prov, reason, payer))

    def bill(self, enc, pat, payer, service_dt: datetime, acct_class, lines, modality="in_person", elective=False):
        rng = self.rng
        acct = self.next_id("acct", "H", 8)
        svc = service_dt.date()
        self.rows["src_billing_account"].append((acct, pat, enc, payer, svc.isoformat(), acct_class))
        total = 0.0
        for code, rvu, charge, prov in lines:
            amt = charge * rng.uniform(0.95, 1.05)
            total += round(amt, 2)
            self.txn(acct, "Charge", svc, amt, code, rvu or None, prov)
        if payer == "PY06":
            self.txn(acct, "Adjustment", svc + timedelta(days=5), -total * 0.40, reason="SELF-PAY DISCOUNT")
            due = total * 0.60
            if rng.random() < 0.32:
                self.txn(acct, "Payment", svc + timedelta(days=rng.randint(20, 150)), -due)
            elif rng.random() < 0.6:
                self.txn(acct, "Adjustment", svc + timedelta(days=rng.randint(150, 200)), -due, reason="BAD DEBT")
            return
        base, allowed, pshare, (lo, hi) = PAYER_BEHAVIOR[payer]
        p_deny = base + (0.13 if modality == "audio" else 0) + (0.12 if (elective and payer in ("PY02", "PY05")) else 0) + (0.03 if acct_class == "Inpatient" else 0)
        claim_day = svc + timedelta(days=rng.randint(2, 6))
        decided = claim_day + timedelta(days=rng.randint(lo, hi))
        allowed_amt = total * allowed
        if rng.random() < p_deny:
            if modality == "audio" and rng.random() < 0.6:
                reason = "DR07"
            elif elective and payer in ("PY02", "PY05") and rng.random() < 0.7:
                reason = "DR01"
            else:
                weights = [("DR01", 24), ("DR02", 22), ("DR03", 16), ("DR04", 20), ("DR05", 6), ("DR06", 12)]
                if payer == "PY01":  # traditional Medicare rarely needs prior auth; coding and necessity dominate
                    weights = [("DR01", 5), ("DR02", 12), ("DR03", 26), ("DR04", 32), ("DR05", 7), ("DR06", 18)]
                reason = wchoice(rng, weights)
            self.txn(acct, "Denial", decided, 0.0, reason=reason, payer=payer)
            r = rng.random()
            if r < 0.55:  # appeal overturned
                paid_day = decided + timedelta(days=rng.randint(30, 70))
                self.txn(acct, "Payment", paid_day, -allowed_amt * (1 - pshare), payer=payer)
                self.txn(acct, "Adjustment", paid_day, -(total - allowed_amt), reason="CONTRACTUAL")
                if pshare:
                    self.patient_balance(acct, paid_day, allowed_amt * pshare)
            elif r < 0.85:
                self.txn(acct, "Adjustment", decided + timedelta(days=rng.randint(45, 100)), -total, reason=reason)
            return  # else: still open, sits in A/R
        self.txn(acct, "Payment", decided, -allowed_amt * (1 - pshare), payer=payer)
        self.txn(acct, "Adjustment", decided, -(total - allowed_amt), reason="CONTRACTUAL")
        if pshare:
            self.patient_balance(acct, decided, allowed_amt * pshare)

    def patient_balance(self, acct, from_day: date, amount: float):
        rng = self.rng
        if rng.random() < 0.72:
            self.txn(acct, "Payment", from_day + timedelta(days=rng.randint(15, 90)), -amount)
        elif rng.random() < 0.5:
            self.txn(acct, "Adjustment", from_day + timedelta(days=rng.randint(150, 210)), -amount, reason="BAD DEBT")

    # ---------- planted defects ----------
    def plant_defects(self):
        rng = self.rng
        enc = self.rows["src_encounter"]
        for row in rng.sample([r for r in enc if r[2] == "Outpatient"], 6):
            enc.append(row)  # exact duplicate rows
        lwbs = [i for i, r in enumerate(enc) if r[10] == "Left Without Being Seen"]
        for i in rng.sample(lwbs, 4):
            r = list(enc[i])
            r[7], r[8] = r[8], r[7]  # end before start
            enc[i] = tuple(r)
        appts = self.rows["src_appointment"]
        for i in rng.sample([i for i, r in enumerate(appts) if r[8] == "Cancelled"], 5):
            r = list(appts[i])
            r[2] = "P9999"  # provider not in src_provider
            appts[i] = tuple(r)
        txns = self.rows["src_billing_txn"]
        for i in rng.sample([i for i, r in enumerate(txns) if r[2] == "Charge"], 7):
            r = list(txns[i])
            r[4] = None
            txns[i] = tuple(r)
        hist = self.rows["src_patient_history"]
        for row in rng.sample(hist, 2):
            hist.append(row)

    def build(self):
        self.reference()
        self.patients_and_history()
        self.appointments()
        self.acute_care()
        self.plant_defects()
        return self.rows


def generate(path=SOURCE_DB, seed: int = SEED) -> dict[str, int]:
    rows = Builder(seed).build()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.executescript((SQL / "source_ddl.sql").read_text())
    counts = {}
    for table, data in rows.items():
        if not data:
            continue
        ph = ",".join("?" * len(data[0]))
        con.executemany(f"INSERT INTO {table} VALUES ({ph})", data)
        counts[table] = len(data)
    con.commit()
    con.close()
    return counts


if __name__ == "__main__":
    for t, n in generate().items():
        print(f"{t:24s} {n:>8,}")
