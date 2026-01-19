# backend/optimizer.py
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Dict, List, Tuple, Set
import math
import pandas as pd

from data.fake_data import Room, Module

# Créneaux fixes par niveau (1h30) + pause 15 min implicite entre slots
LEVEL_SLOTS = {
    "L1": time(8, 30),
    "L2": time(10, 15),
    "L3": time(12, 0),
    "M1": time(13, 45),
    "M2": time(15, 30),
}

@dataclass
class ExamAllocationRow:
    exam_id: str
    module_id: str
    module_name: str
    module_code: str      # ✅ NEW
    semester: str         # ✅ NEW
    dept: str
    formation: str
    level: str
    professor_id: str
    coef: int
    start_dt: datetime
    room_id: str
    room_name: str
    room_dept: str
    room_exam_capacity: int
    students_assigned: int
    students_total: int



def _iter_days(start_day: date, nb_days: int, gap_one_day: bool = True) -> List[date]:
    """
    - Weekend: vendredi (4) et samedi (5) -> ignorés
    - gap_one_day=True : on prend un jour sur deux (pause 1 jour entre examens)
    """
    valid_days: List[date] = []
    cur = start_day

    while len(valid_days) < nb_days:
        # Python weekday: Monday=0 ... Sunday=6
        # Friday=4, Saturday=5
        if cur.weekday() not in (4, 5):
            valid_days.append(cur)
        cur = cur + timedelta(days=1)

    if gap_one_day:
        # un jour sur deux => pause 1 jour entre examens
        valid_days = valid_days[::2]

    return valid_days


def _slot_dt(day: date, level: str) -> datetime:
    return datetime.combine(day, LEVEL_SLOTS[level])


def _rooms_by_dept(rooms: List[Room]) -> Dict[str, List[Room]]:
    d: Dict[str, List[Room]] = {}
    for r in rooms:
        d.setdefault(r.dept, []).append(r)
    return d


def generate_schedule_multisalles(
    rooms: List[Room],
    modules: List[Module],
    start_day: date,
    nb_days: int,
) -> pd.DataFrame:
    """
    Stratégie greedy réaliste:
    - Chaque module a un level => créneau imposé
    - Pour un module: nb_salles = ceil(nb_etudiants / 20)
    - On réserve d'abord les salles du même département, puis on emprunte
    - On évite:
        - salle double-bookée au même slot
        - étudiant > 1 examen/jour
        - prof > 3 examens/jour
    """
    rooms_by_dept = _rooms_by_dept(rooms)
    all_rooms_sorted = sorted(rooms, key=lambda r: (r.dept, r.id))

    # Tracking
    room_busy: Set[Tuple[str, datetime]] = set()               # (room_id, slot_dt)
    student_exam_day: Dict[str, Set[date]] = {}                # sid -> days
    prof_exam_day_count: Dict[Tuple[str, date], int] = {}      # (pid, day) -> count

    # Group modules by (dept, formation, level), keep order
    # We'll schedule "one module per group per day" to avoid impossible stacks
    grouped: Dict[Tuple[str, str, str], List[Module]] = {}
    for m in modules:
        grouped.setdefault((m.dept, m.formation, m.level), []).append(m)

    # Sort modules in each group (stable)
    for k in grouped:
        grouped[k] = sorted(grouped[k], key=lambda x: x.id)

    rows: List[ExamAllocationRow] = []
    exam_counter = 1

    days = _iter_days(start_day, nb_days, gap_one_day=True)

    levels_order = ["L1", "L2", "L3", "M1", "M2"]

    for day in days:
        for level in levels_order:
            slot = _slot_dt(day, level)

            matching_groups = [gk for gk in grouped.keys() if gk[2] == level]
            matching_groups = sorted(matching_groups, key=lambda x: (x[0], x[1], x[2]))

            for gk in matching_groups:
                if not grouped[gk]:
                    continue
                mod = grouped[gk][0]

                # Prof max 3 exams/day
                key_pd = (mod.professor_id, day)
                if prof_exam_day_count.get(key_pd, 0) >= 3:
                    continue

                # Student max 1 exam/day
                ok_students = True
                for sid in mod.students:
                    if day in student_exam_day.get(sid, set()):
                        ok_students = False
                        break
                if not ok_students:
                    continue

                total = len(mod.students)
                per_room = 20
                needed_rooms = math.ceil(total / per_room)

                # Choose rooms: priority = same dept rooms first, then borrow any
                preferred = rooms_by_dept.get(mod.dept, [])
                preferred = [r for r in preferred if (r.id, slot) not in room_busy]

                borrowed = [r for r in all_rooms_sorted if (r.id, slot) not in room_busy and r.dept != mod.dept]

                chosen: List[Room] = []
                chosen.extend(preferred[:needed_rooms])
                if len(chosen) < needed_rooms:
                    chosen.extend(borrowed[: (needed_rooms - len(chosen))])

                if len(chosen) < needed_rooms:
                    continue

                exam_id = f"EX{exam_counter:05d}"
                exam_counter += 1

                for i, room in enumerate(chosen):
                    assigned = per_room if i < needed_rooms - 1 else (total - per_room * (needed_rooms - 1))
                    rows.append(ExamAllocationRow(
                        module_code=mod.code,
semester=mod.semester,

                        exam_id=exam_id,
                        module_id=mod.id,
                        module_name=mod.name,
                        dept=mod.dept,
                        formation=mod.formation,
                        level=mod.level,
                        professor_id=mod.professor_id,
                        coef=mod.coef,                 # ✅ NEW
                        start_dt=slot,
                        room_id=room.id,
                        room_name=room.name,
                        room_dept=room.dept,
                        room_exam_capacity=room.exam_capacity,
                        students_assigned=assigned,
                        students_total=total,
                    ))
                    room_busy.add((room.id, slot))

                for sid in mod.students:
                    student_exam_day.setdefault(sid, set()).add(day)

                prof_exam_day_count[key_pd] = prof_exam_day_count.get(key_pd, 0) + 1

                grouped[gk].pop(0)

    # Unplanned
    for gk, remaining in grouped.items():
        for mod in remaining:
            exam_id = f"UNPLANNED_{mod.id}"
            rows.append(ExamAllocationRow(
               module_code=mod.code,
semester=mod.semester,

                exam_id=exam_id,
                module_id=mod.id,
                module_name=mod.name,
                dept=mod.dept,
                formation=mod.formation,
                level=mod.level,
                professor_id=mod.professor_id,
                coef=mod.coef,                     # ✅ NEW
                start_dt=datetime.combine(start_day, time(0, 0)),
                room_id="UNPLANNED",
                room_name="Non planifié",
                room_dept="",
                room_exam_capacity=0,
                students_assigned=0,
                students_total=len(mod.students),
            ))

    df = pd.DataFrame([r.__dict__ for r in rows])
    return df


def detect_conflicts(df: pd.DataFrame) -> pd.DataFrame:
    conflicts = []

    planned = df[df["room_id"] != "UNPLANNED"].copy()
    unplanned = df[df["room_id"] == "UNPLANNED"].copy()

    for _, r in unplanned.iterrows():
        conflicts.append({
            "Type": "Non planifié",
            "Détail": f"{r['module_id']} - {r['module_name']} (lvl {r['level']}) non planifié",
            "Slot": "",
        })

    if planned.empty:
        return pd.DataFrame(conflicts)

    dup_room = planned.duplicated(subset=["room_id", "start_dt"], keep=False)
    for _, r in planned[dup_room].iterrows():
        conflicts.append({
            "Type": "Salle",
            "Détail": f"Salle {r['room_name']} réservée deux fois au même créneau ({r['module_id']})",
            "Slot": r["start_dt"].strftime("%Y-%m-%d %H:%M"),
        })

    over = planned[planned["students_assigned"] > planned["room_exam_capacity"]]
    for _, r in over.iterrows():
        conflicts.append({
            "Type": "Capacité",
            "Détail": f"{r['room_name']} dépasse capacité ({r['students_assigned']}/{r['room_exam_capacity']})",
            "Slot": r["start_dt"].strftime("%Y-%m-%d %H:%M"),
        })

    dup_prof = planned.duplicated(subset=["professor_id", "start_dt"], keep=False)
    for _, r in planned[dup_prof].iterrows():
        conflicts.append({
            "Type": "Professeur",
            "Détail": f"Prof {r['professor_id']} a plusieurs examens au même créneau ({r['module_id']})",
            "Slot": r["start_dt"].strftime("%Y-%m-%d %H:%M"),
        })

    return pd.DataFrame(conflicts)


def utilization_by_room(df: pd.DataFrame) -> pd.DataFrame:
    planned = df[df["room_id"] != "UNPLANNED"].copy()
    if planned.empty:
        return pd.DataFrame(columns=["room_name", "slots_used", "avg_fill"])

    agg = planned.groupby(["room_name", "room_dept"]).agg(
        slots_used=("start_dt", "nunique"),
        avg_fill=("students_assigned", "mean"),
    ).reset_index()

    return agg.sort_values(by=["slots_used", "avg_fill"], ascending=[False, False])


def utilization_by_dept(df: pd.DataFrame) -> pd.DataFrame:
    planned = df[df["room_id"] != "UNPLANNED"].copy()
    if planned.empty:
        return pd.DataFrame(columns=["dept", "rooms_used", "alloc_rows"])

    agg = planned.groupby("dept").agg(
        rooms_used=("room_id", "nunique"),
        alloc_rows=("exam_id", "count"),
    ).reset_index()
    return agg.sort_values(by="rooms_used", ascending=False)
