""" # data/fake_data.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple
import random


# --------- Structures ----------
@dataclass(frozen=True)
class Room:
    id: str
    name: str
    dept: str          # "Informatique", "Biologie", ...
    exam_capacity: int # capacity used during exams (20)


@dataclass(frozen=True)
class Module:
    id: str
    name: str
    dept: str
    formation: str     # e.g. "Licence Info", "Master Info - IA"
    level: str         # "L1", "L2", "L3", "M1", "M2"
    professor_id: str
    duration_min: int  # 90
    coef: int          # ✅ NEW: 1 / 2 / 3
    students: List[str]


def _make_students(prefix: str, count: int) -> List[str]:
    return [f"{prefix}{i:04d}" for i in range(1, count + 1)]


def build_boumerdes_dataset(seed: int = 7) -> Dict[str, object]:
    random.seed(seed)

    # --------- Departments ----------
    depts = [
        "Informatique",
        "Biologie",
        "Médecine",
        "Sciences de la matière",
        "Sciences & Technologie",
        "Mathématiques",
    ]

    # --------- Rooms (32 rooms total, exam capacity fixed to 20) ----------
    # Informatique: 8, Math: 5, Bio: 6, Med: 7, Matière: 4, ST: 2  => 32
    rooms: List[Room] = []

    def add_rooms(dept: str, n: int, prefix: str):
        for i in range(1, n + 1):
            rid = f"{prefix}{i}"
            rooms.append(Room(id=rid, name=f"{dept} - Salle {i}", dept=dept, exam_capacity=20))

    add_rooms("Informatique", 8, "INF_S")
    add_rooms("Mathématiques", 5, "MATH_S")
    add_rooms("Biologie", 6, "BIO_S")
    add_rooms("Médecine", 7, "MED_S")
    add_rooms("Sciences de la matière", 4, "MAT_S")
    add_rooms("Sciences & Technologie", 2, "ST_S")

    # --------- Professors (simple pool per dept) ----------
    professors: Dict[str, Dict[str, str]] = {}
    prof_id = 1
    for d in depts:
        for _ in range(8):
            pid = f"P{prof_id}"
            professors[pid] = {"name": f"Prof {pid}", "dept": d}
            prof_id += 1

    # Helper to pick a professor from same dept
    profs_by_dept: Dict[str, List[str]] = {}
    for pid, info in professors.items():
        profs_by_dept.setdefault(info["dept"], []).append(pid)

    # --------- Students per dept/level ----------
    level_counts = {"L1": 200, "L2": 160, "L3": 120, "M1": 60, "M2": 40}

    students_by_dept_level: Dict[Tuple[str, str], List[str]] = {}
    for d in depts:
        for lvl, cnt in level_counts.items():
            prefix = d[:3].upper().replace("É", "E").replace("&", "X")
            students_by_dept_level[(d, lvl)] = _make_students(f"{prefix}_{lvl}_", cnt)

    # --------- Formations ----------
    formations = {
        "Informatique": [
            "Licence Info",
            "Master Info - IA",
            "Master Info - GL",
        ],
        "Mathématiques": ["Licence Math", "Master Math - Analyse", "Master Math - Stats"],
        "Biologie": ["Licence Bio", "Master Bio - Microbio", "Master Bio - Biochimie"],
        "Médecine": ["Licence Santé", "Master Santé - SP", "Master Santé - Biotech"],
        "Sciences de la matière": ["Licence Matière", "Master Matière - Matériaux", "Master Matière - Energétique"],
        "Sciences & Technologie": ["Licence ST (L1)", "Licence ST (Tronc)"],
    }

    # --------- Modules ----------

    
    def make_modules_for(dept: str, formation: str, level: str, base_students: List[str], mstart: int) -> List[Module]:
        mods: List[Module] = []
        for k in range(1, 7):
            mid = f"{dept[:3].upper()}_{formation[:3].upper()}_{level}_{mstart+k}"
            pid = random.choice(profs_by_dept[dept])

            # ✅ NEW: coefficient (1/2/3)
            coef = random.choice([1, 2, 3])

            # Petit chevauchement inter-spécialité (optionnel)
            students = base_students.copy()
            if random.random() < 0.25:
                other_dept = random.choice([x for x in depts if x != dept])
                other = students_by_dept_level[(other_dept, level)]
                students = students[: int(len(students) * 0.9)] + other[: int(len(students) * 0.1)]

            mods.append(Module(
                id=mid,
                name=f"{formation} - {level} - Module {k}",
                dept=dept,
                formation=formation,
                level=level,
                professor_id=pid,
                duration_min=90,
                coef=coef,          # ✅ NEW
                students=students,
            ))
        return mods

    modules: List[Module] = []
    mstart = 0
    for d in depts:
        for f in formations[d]:
            if "Licence" in f and "(L1)" in f:
                levels_for_f = ["L1"]
            elif "Licence" in f:
                levels_for_f = ["L1", "L2", "L3"]
            else:
                levels_for_f = ["M1", "M2"]

            for lvl in levels_for_f:
                base_students = students_by_dept_level[(d, lvl)]
                mods = make_modules_for(d, f, lvl, base_students, mstart)
                modules.extend(mods)
                mstart += 6

    return {
        "departments": depts,
        "rooms": rooms,
        "professors": professors,
        "modules": modules,
        "students_by_dept_level": students_by_dept_level,
        "formations": formations,
    }
 """

# data/fake_data.py
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple
import random


# --------- Structures ----------
@dataclass(frozen=True)
class Room:
    id: str
    name: str
    dept: str          # "Informatique", "Biologie", ...
    exam_capacity: int # capacity used during exams (20)


@dataclass(frozen=True)
class Module:
    id: str
    name: str
    dept: str
    formation: str     # e.g. "Licence Info", "Master Info - IA"
    level: str         # "L1", "L2", "L3", "M1", "M2"
    professor_id: str
    duration_min: int  # 90
    coef: int          # 1 / 2 / 3
    semester: str      # ✅ NEW: "S1" / "S2"
    code: str          # ✅ NEW: code court matière
    students: List[str]


def _make_students(prefix: str, count: int) -> List[str]:
    return [f"{prefix}{i:04d}" for i in range(1, count + 1)]


def build_boumerdes_dataset(seed: int = 7) -> Dict[str, object]:
    random.seed(seed)

    # --------- Departments ----------
    depts = [
        "Informatique",
        "Biologie",
        "Médecine",
        "Sciences de la matière",
        "Sciences & Technologie",
        "Mathématiques",
    ]

    # --------- Rooms (32 rooms total, exam capacity fixed to 20) ----------
    rooms: List[Room] = []

    def add_rooms(dept: str, n: int, prefix: str):
        for i in range(1, n + 1):
            rid = f"{prefix}{i}"
            rooms.append(Room(id=rid, name=f"{dept} - Salle {i}", dept=dept, exam_capacity=20))

    add_rooms("Informatique", 8, "INF_S")
    add_rooms("Mathématiques", 5, "MATH_S")
    add_rooms("Biologie", 6, "BIO_S")
    add_rooms("Médecine", 7, "MED_S")
    add_rooms("Sciences de la matière", 4, "MAT_S")
    add_rooms("Sciences & Technologie", 2, "ST_S")

    # --------- Professors ----------
    professors: Dict[str, Dict[str, str]] = {}
    prof_id = 1
    for d in depts:
        for _ in range(8):
            pid = f"P{prof_id}"
            professors[pid] = {"name": f"Prof {pid}", "dept": d}
            prof_id += 1

    # Helper to pick a professor from same dept
    profs_by_dept: Dict[str, List[str]] = {}
    for pid, info in professors.items():
        profs_by_dept.setdefault(info["dept"], []).append(pid)

    # --------- Students per dept/level ----------
    level_counts = {"L1": 200, "L2": 160, "L3": 120, "M1": 60, "M2": 40}

    students_by_dept_level: Dict[Tuple[str, str], List[str]] = {}
    for d in depts:
        for lvl, cnt in level_counts.items():
            prefix = d[:3].upper().replace("É", "E").replace("&", "X")
            students_by_dept_level[(d, lvl)] = _make_students(f"{prefix}_{lvl}_", cnt)

    # --------- Formations ----------
    formations = {
        "Informatique": [
            "Licence Info",
            "Master Info - IA",
            "Master Info - GL",
        ],
        "Mathématiques": ["Licence Math", "Master Math - Analyse", "Master Math - Stats"],
        "Biologie": ["Licence Bio", "Master Bio - Microbio", "Master Bio - Biochimie"],
        "Médecine": ["Licence Santé", "Master Santé - SP", "Master Santé - Biotech"],
        "Sciences de la matière": ["Licence Matière", "Master Matière - Matériaux", "Master Matière - Energétique"],
        "Sciences & Technologie": ["Licence ST (L1)", "Licence ST (Tronc)"],
    }

    # --------- Modules ----------
    def make_modules_for(dept: str, formation: str, level: str, base_students: List[str], mstart: int) -> List[Module]:
        mods: List[Module] = []
        for k in range(1, 7):
            mid = f"{dept[:3].upper()}_{formation[:3].upper()}_{level}_{mstart+k}"
            pid = random.choice(profs_by_dept[dept])

            # coefficient (1/2/3)
            coef = random.choice([1, 2, 3])

            # ✅ NEW: semester (3 modules S1 + 3 modules S2)
            semester = "S1" if k <= 3 else "S2"

            # ✅ NEW: code matière court (tu peux changer le format plus tard)
            code = f"{dept[:3].upper()}-{level}-{k}"

            # Petit chevauchement inter-spécialité (optionnel)
            students = base_students.copy()
            if random.random() < 0.25:
                other_dept = random.choice([x for x in depts if x != dept])
                other = students_by_dept_level[(other_dept, level)]
                students = students[: int(len(students) * 0.9)] + other[: int(len(students) * 0.1)]

            mods.append(Module(
                id=mid,
                name=f"{formation} - {level} - Module {k}",
                dept=dept,
                formation=formation,
                level=level,
                professor_id=pid,
                duration_min=90,
                coef=coef,
                semester=semester,  # ✅ NEW
                code=code,          # ✅ NEW
                students=students,
            ))
        return mods

    modules: List[Module] = []
    mstart = 0
    for d in depts:
        for f in formations[d]:
            if "Licence" in f and "(L1)" in f:
                levels_for_f = ["L1"]
            elif "Licence" in f:
                levels_for_f = ["L1", "L2", "L3"]
            else:
                levels_for_f = ["M1", "M2"]

            for lvl in levels_for_f:
                base_students = students_by_dept_level[(d, lvl)]
                mods = make_modules_for(d, f, lvl, base_students, mstart)
                modules.extend(mods)
                mstart += 6

    return {
        "departments": depts,
        "rooms": rooms,
        "professors": professors,
        "modules": modules,
        "students_by_dept_level": students_by_dept_level,
        "formations": formations,
    }
