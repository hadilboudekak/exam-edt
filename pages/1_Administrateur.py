""" import streamlit as st
import pandas as pd
from datetime import date
import io

from data.fake_data import build_boumerdes_dataset
from backend.optimizer import generate_schedule_multisalles

# PDF
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

FAC_NAME = "Faculté des Sciences - Université de Boumerdès"

# ---------------- Helpers ----------------
def _build_matrix_for_slot(df_slot: pd.DataFrame, selected_level: str) -> pd.DataFrame:
    mods = (
        df_slot.groupby(["exam_id", "module_name", "coef"], as_index=False)
        .size()[["exam_id", "module_name", "coef"]]
    )
    col_names = [f"{r.module_name} (coef {r.coef})" for r in mods.itertuples(index=False)]
    exam_to_col = {r.exam_id: f"{r.module_name} (coef {r.coef})" for r in mods.itertuples(index=False)}

    rooms_per_exam = df_slot.groupby("exam_id")["room_id"].nunique().to_dict()
    max_groups = max(rooms_per_exam.values()) if rooms_per_exam else 0

    groups = [f"{selected_level}-G{i}" for i in range(1, max_groups + 1)]
    matrix = pd.DataFrame("", index=groups, columns=col_names)

    for exam_id, eg in df_slot.groupby("exam_id"):
        col = exam_to_col.get(exam_id)
        if not col:
            continue
        rooms_sorted = sorted(eg["room_name"].unique().tolist())
        for i, room_name in enumerate(rooms_sorted, start=1):
            gname = f"{selected_level}-G{i}"
            if gname in matrix.index and col in matrix.columns:
                matrix.loc[gname, col] = room_name

    return matrix


def _pdf_color_for_coef(col_name: str):
    if "(coef 3)" in col_name:
        return colors.HexColor("#ffcccc")
    if "(coef 2)" in col_name:
        return colors.HexColor("#fff2cc")
    if "(coef 1)" in col_name:
        return colors.HexColor("#d9ead3")
    return colors.white


def build_week_pdf(df_all: pd.DataFrame, dept: str, level: str) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=18,
        rightMargin=18,
        topMargin=18,
        bottomMargin=18
    )
    styles = getSampleStyleSheet()

    story = []
    story.append(Paragraph(f"<b>{FAC_NAME}</b>", styles["Title"]))
    story.append(Paragraph(f"<b>Spécialité:</b> {dept} &nbsp;&nbsp; | &nbsp;&nbsp; <b>Niveau:</b> {level}", styles["Heading2"]))
    story.append(Spacer(1, 12))

    df = df_all[(df_all["dept"] == dept) & (df_all["level"] == level) & (df_all["room_id"] != "UNPLANNED")].copy()
    if df.empty:
        story.append(Paragraph("Aucun examen planifié pour cette spécialité/niveau.", styles["Normal"]))
        doc.build(story)
        out = buffer.getvalue()
        buffer.close()
        return out

    df["date"] = pd.to_datetime(df["start_dt"]).dt.strftime("%Y-%m-%d")
    df["heure"] = pd.to_datetime(df["start_dt"]).dt.strftime("%H:%M")

    slot_order = ["08:30", "10:15", "12:00", "13:45", "15:30"]

    for date_str in sorted(df["date"].unique().tolist()):
        story.append(Paragraph(f"<b>Date :</b> {date_str}", styles["Heading3"]))
        day_df = df[df["date"] == date_str].copy()

        for slot_str in slot_order:
            slot_df = day_df[day_df["heure"] == slot_str].copy()
            if slot_df.empty:
                continue

            story.append(Paragraph(f"<b>Créneau :</b> {slot_str}", styles["Heading4"]))
            story.append(Spacer(1, 6))

            matrix = _build_matrix_for_slot(slot_df, level)

            header = ["Groupes"] + list(matrix.columns)
            data = [header]
            for idx in matrix.index:
                data.append([idx] + [matrix.loc[idx, c] for c in matrix.columns])

            t = Table(data, repeatRows=1)

            ts = TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTSIZE", (0, 0), (-1, 0), 10),
            ])

            # Couleurs par coef dans l'entête des colonnes
            for j, col in enumerate(matrix.columns, start=1):
                ts.add("BACKGROUND", (j, 0), (j, 0), _pdf_color_for_coef(col))

            t.setStyle(ts)
            story.append(t)
            story.append(Spacer(1, 10))

        story.append(Spacer(1, 14))

    story.append(Paragraph(
        "Légende Coef : "
        "<font color='#cc0000'>Coef 3</font> | "
        "<font color='#b59b00'>Coef 2</font> | "
        "<font color='#2d7d2d'>Coef 1</font>",
        styles["Normal"]
    ))

    doc.build(story)
    out = buffer.getvalue()
    buffer.close()
    return out


# ---------------- Guard Admin ----------------
if st.session_state.get("role") != "ADMIN":
    st.error("Accès refusé. Connecte-toi en tant qu'Administrateur depuis l'accueil.")
    st.stop()

st.title("👨‍💼 Administrateur examens")
st.caption(f"Connecté en tant que : {st.session_state.get('user')}")
st.divider()

# ---------------- Inputs ----------------
st.subheader("⚙️ Génération de l'EDT (par spécialité + niveau)")

col1, col2, col3 = st.columns([1, 1, 1])
with col1:
    start_day = st.date_input("Date de début", value=date.today())
with col2:
    nb_days = st.number_input("Nombre de jours", min_value=1, max_value=30, value=10)
with col3:
    st.text_input("Capacité salle (période examen)", value="20", disabled=True)

dataset = build_boumerdes_dataset()
rooms = dataset["rooms"]
modules = dataset["modules"]
professors = dataset["professors"]

dept_list = sorted(dataset["departments"])
level_list = ["L1", "L2", "L3", "M1", "M2"]

dept = st.selectbox("Spécialité / Département", dept_list, key="dept_choice")
level = st.selectbox("Niveau", level_list, key="level_choice")

# ---------------- Generate ----------------
if st.button("🚀 Générer EDT pour cette spécialité + niveau"):
    df = generate_schedule_multisalles(rooms, modules, start_day=start_day, nb_days=int(nb_days))
    st.session_state.schedule_df = df
    st.success("EDT généré ✅")

st.divider()

df_all = st.session_state.get("schedule_df")
if df_all is None or df_all.empty:
    st.info("Clique sur **Générer** pour voir l’EDT.")
    st.stop()

# Planned only
df_planned = df_all[df_all["room_id"] != "UNPLANNED"].copy()
df_planned["date"] = pd.to_datetime(df_planned["start_dt"]).dt.strftime("%Y-%m-%d")
df_planned["heure"] = pd.to_datetime(df_planned["start_dt"]).dt.strftime("%H:%M")

# ---------------- Affichage EDT ----------------
st.subheader("📅 EDT (Groupes × Modules → Salle)")

df_f = df_planned[(df_planned["dept"] == dept) & (df_planned["level"] == level)].copy()
if df_f.empty:
    st.warning("Aucune donnée pour cette spécialité/niveau dans la période.")
    st.stop()

date_choice = st.selectbox("Jour", sorted(df_f["date"].unique().tolist()))
df_d = df_f[df_f["date"] == date_choice].copy()

slot_choice = st.selectbox("Créneau", sorted(df_d["heure"].unique().tolist()))
df_slot = df_d[df_d["heure"] == slot_choice].copy()

if df_slot.empty:
    st.warning("Aucun examen à ce créneau.")
    st.stop()

st.markdown(f"<h2 style='text-align:center;margin-bottom:0;'>{FAC_NAME}</h2>", unsafe_allow_html=True)
st.markdown(
    f"<h3 style='text-align:center;margin-top:6px;'>Spécialité: {dept} | Niveau: {level}</h3>",
    unsafe_allow_html=True
)
st.markdown(
    f"<h4 style='text-align:center;margin-top:0;'>Date: {date_choice} | Heure: {slot_choice}</h4>",
    unsafe_allow_html=True
)

matrix = _build_matrix_for_slot(df_slot, level)

def col_style(col):
    if "(coef 3)" in col:
        return "background-color: #ffcccc;"
    if "(coef 2)" in col:
        return "background-color: #fff2cc;"
    if "(coef 1)" in col:
        return "background-color: #d9ead3;"
    return ""

styled = (
    matrix.style
    .set_properties(**{"text-align": "center"})
    .set_table_styles([
        {"selector": f"th.col_heading.level0.col{i}", "props": col_style(c)}
        for i, c in enumerate(matrix.columns)
    ])
)

st.dataframe(styled, use_container_width=True)

st.markdown(
    
    <div style="margin-top:10px;">
      <b>Légende Coef :</b>
      <span style="display:inline-block;width:14px;height:14px;background:#ffcccc;border:1px solid #999;margin-left:10px;"></span> Coef 3
      <span style="display:inline-block;width:14px;height:14px;background:#fff2cc;border:1px solid #999;margin-left:10px;"></span> Coef 2
      <span style="display:inline-block;width:14px;height:14px;background:#d9ead3;border:1px solid #999;margin-left:10px;"></span> Coef 1
    </div>
    ,
    unsafe_allow_html=True
)

st.divider()

# ---------------- PDF export week ----------------
st.subheader("📄 Export PDF (toute la semaine)")

pdf_week = build_week_pdf(df_all, dept, level)
st.download_button(
    label="⬇️ Télécharger l’EDT (Semaine complète) en PDF",
    data=pdf_week,
    file_name=f"EDT_{dept}_{level}_SEMAINE.pdf",
    mime="application/pdf",
)
 """
import streamlit as st
import pandas as pd
from datetime import date
import io

from backend.db import get_connection
from data.fake_data import build_boumerdes_dataset
from backend.optimizer import generate_schedule_multisalles

# PDF
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors

FAC_NAME = "Faculté des Sciences - Université de Boumerdès"
UNI_NAME = "Université M'Hamed Bougara"
ACADEMIC_YEAR = "2025/2026"


# =========================
# DB FUNCTIONS (EDT)
# =========================
def _add_column_if_missing(conn, table: str, column: str, col_type: str):
    cols = pd.read_sql(f"PRAGMA table_info({table})", conn)["name"].tolist()
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
        conn.commit()

def ensure_db(conn):
    cur = conn.cursor()

    # 1) Création minimale edt_versions (compatible anciennes DB)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS edt_versions (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      label TEXT NOT NULL,
      status TEXT NOT NULL DEFAULT 'DRAFT',
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)
    conn.commit()

    # 2) Migration: ajouter colonnes manquantes
    _add_column_if_missing(conn, "edt_versions", "semester", "TEXT")
    _add_column_if_missing(conn, "edt_versions", "start_day", "TEXT")
    _add_column_if_missing(conn, "edt_versions", "nb_days", "INTEGER")

    # 3) Autres tables
    cur.execute("""
    CREATE TABLE IF NOT EXISTS edt_rows (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      version_id INTEGER NOT NULL,
      dept TEXT,
      level TEXT,
      semester TEXT,
      exam_id TEXT,
      module_name TEXT,
      coef INTEGER,
      room_id TEXT,
      room_name TEXT,
      start_dt TEXT,
      FOREIGN KEY(version_id) REFERENCES edt_versions(id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS edt_validations (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      version_id INTEGER NOT NULL,
      role TEXT NOT NULL,           -- ADMIN / VICE_DOYEN
      status TEXT NOT NULL,         -- APPROVED / REJECTED
      comment TEXT,
      validated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(version_id) REFERENCES edt_versions(id)
    )
    """)

    conn.commit()


def get_last_versions(conn, limit=10) -> pd.DataFrame:
    return pd.read_sql("""
        SELECT id, label, semester, start_day, nb_days, status, created_at
        FROM edt_versions
        ORDER BY created_at DESC
        LIMIT ?
    """, conn, params=[limit])

def norm(s):
    return (s or "").strip().lower()

def publish_schedule(conn, df_all: pd.DataFrame, label: str, semester: str, start_day: date, nb_days: int) -> int:
    if df_all is None or df_all.empty:
        raise ValueError("EDT vide")

    df = df_all.copy()
    if "room_id" in df.columns:
        df = df[df["room_id"] != "UNPLANNED"].copy()

    cur = conn.cursor()

    cur.execute("""
        INSERT INTO edt_versions(label, semester, start_day, nb_days, status)
        VALUES (?, ?, ?, ?, 'PUBLISHED')
    """, (label, semester, str(start_day), int(nb_days)))
    version_id = cur.lastrowid

    def s(v):
        if v is None or (isinstance(v, float) and pd.isna(v)) or pd.isna(v):
            return None
        return str(v)

    rows = []
    for _, r in df.iterrows():
        rows.append((
    version_id,
    norm(r.get("dept")),      # ✅ DEPARTEMENT NORMALISÉ
    str(r.get("level")),
    semester,
    str(r.get("exam_id")),
    str(r.get("module_name")),
    int(r.get("coef")) if r.get("coef") is not None else None,
    str(r.get("room_id")),
    str(r.get("room_name")),
    str(r.get("start_dt")),
))


    cur.executemany("""
        INSERT INTO edt_rows(
          version_id, dept, level, semester,
          exam_id, module_name, coef,
          room_id, room_name, start_dt
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)

    cur.execute("""
        INSERT INTO edt_validations(version_id, role, status, comment)
        VALUES (?, 'ADMIN', 'APPROVED', 'EDT publié par admin')
    """, (version_id,))

    conn.commit()
    return version_id


# =========================
# HELPERS (PDF + UI)
# =========================
def _pdf_color_by_coef(coef: int):
    if coef == 3:
        return colors.HexColor("#ffcccc")
    if coef == 2:
        return colors.HexColor("#fff2cc")
    return colors.HexColor("#d9ead3")


def _day_name_fr(d: date) -> str:
    days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
    return days[d.weekday()]


def _build_matrix_for_slot(df_slot: pd.DataFrame, selected_level: str) -> pd.DataFrame:
    mods = (
        df_slot.groupby(["exam_id", "module_name", "coef"], as_index=False)
        .size()[["exam_id", "module_name", "coef"]]
    )
    col_names = [f"{r.module_name} (coef {r.coef})" for r in mods.itertuples(index=False)]
    exam_to_col = {r.exam_id: f"{r.module_name} (coef {r.coef})" for r in mods.itertuples(index=False)}

    rooms_per_exam = df_slot.groupby("exam_id")["room_id"].nunique().to_dict()
    max_groups = max(rooms_per_exam.values()) if rooms_per_exam else 0

    groups = [f"{selected_level}-G{i}" for i in range(1, max_groups + 1)]
    matrix = pd.DataFrame("", index=groups, columns=col_names)

    for exam_id, eg in df_slot.groupby("exam_id"):
        col = exam_to_col.get(exam_id)
        if not col:
            continue
        rooms_sorted = sorted(eg["room_name"].unique().tolist())
        for i, room_name in enumerate(rooms_sorted, start=1):
            gname = f"{selected_level}-G{i}"
            if gname in matrix.index and col in matrix.columns:
                matrix.loc[gname, col] = room_name

    return matrix


def build_week_pdf_umbb(df_all: pd.DataFrame, dept: str, level: str, semester: str) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=18,
        rightMargin=18,
        topMargin=18,
        bottomMargin=18
    )
    styles = getSampleStyleSheet()

    story = []
    story.append(Paragraph(UNI_NAME, styles["Title"]))
    story.append(Paragraph("Faculté des sciences", styles["Heading2"]))
    story.append(Paragraph(f"PLANNING DES EXAMENS DE SEMESTRE - {semester}", styles["Heading1"]))
    story.append(Paragraph(f"{dept} - {level} | Année Universitaire: {ACADEMIC_YEAR}", styles["Heading3"]))
    story.append(Spacer(1, 12))

    df = df_all.copy()
    df = df[(df["dept"] == dept) & (df["level"] == level) & (df["room_id"] != "UNPLANNED")].copy()
    if df.empty:
        story.append(Paragraph("Aucun examen planifié pour cette spécialité/niveau.", styles["Normal"]))
        doc.build(story)
        out = buffer.getvalue()
        buffer.close()
        return out

    df["date_obj"] = pd.to_datetime(df["start_dt"]).dt.date
    df["heure_str"] = pd.to_datetime(df["start_dt"]).dt.strftime("%H:%M:%S")

    dates = sorted(df["date_obj"].unique().tolist())

    exam_by_date, matiere_by_date, coef_by_date, heure_by_date = {}, {}, {}, {}

    for d in dates:
        day_df = df[df["date_obj"] == d].copy()
        exam_ids = sorted(day_df["exam_id"].unique().tolist())
        if not exam_ids:
            continue
        ex = exam_ids[0]
        ex_df = day_df[day_df["exam_id"] == ex].copy()

        rooms_sorted = sorted(ex_df["room_name"].unique().tolist())
        exam_by_date[d] = rooms_sorted

        module_name = ex_df["module_name"].iloc[0]
        coef = int(ex_df["coef"].iloc[0])
        matiere_by_date[d] = module_name
        coef_by_date[d] = coef
        heure_by_date[d] = ex_df["heure_str"].iloc[0]

    max_groups = max((len(exam_by_date.get(d, [])) for d in dates), default=0)
    groups = [f"{level}-G{i}" for i in range(1, max_groups + 1)]

    header0 = ["GROUPES"] + [""] * len(dates)
    row_jour = ["Jour"] + [_day_name_fr(d) for d in dates]
    row_date = ["Date"] + [pd.to_datetime(d).strftime("%d/%m/%Y") for d in dates]
    row_seance = ["Séance"] + [heure_by_date.get(d, "") for d in dates]
    row_matiere = ["Matière"] + [matiere_by_date.get(d, "") for d in dates]
    row_surveil = ["Superviseurs"] + ["" for _ in dates]

    table_data = [header0, row_jour, row_date, row_seance, row_matiere, row_surveil]

    for gi, g in enumerate(groups, start=1):
        row = [g]
        for d in dates:
            rooms_sorted = exam_by_date.get(d, [])
            cell = rooms_sorted[gi - 1] if gi - 1 < len(rooms_sorted) else ""
            row.append(cell)
        table_data.append(row)

    t = Table(table_data, repeatRows=6)
    ts = TableStyle([
        ("GRID", (0, 0), (-1, -1), 1, colors.black),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (0, 5), "Helvetica-Bold"),
        ("FONTNAME", (0, 6), (0, -1), "Helvetica-Bold"),
        ("BACKGROUND", (0, 1), (0, 5), colors.whitesmoke),
        ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
    ])

    matiere_row_idx = 4
    for col_idx, d in enumerate(dates, start=1):
        coef = int(coef_by_date.get(d, 1))
        ts.add("BACKGROUND", (col_idx, matiere_row_idx), (col_idx, matiere_row_idx), _pdf_color_by_coef(coef))

    t.setStyle(ts)
    story.append(t)
    story.append(Spacer(1, 10))

    story.append(Paragraph(
        "Légende Coef : "
        "<font color='#cc0000'>Coef 3</font> | "
        "<font color='#b59b00'>Coef 2</font> | "
        "<font color='#2d7d2d'>Coef 1</font>",
        styles["Normal"]
    ))

    doc.build(story)
    out = buffer.getvalue()
    buffer.close()
    return out


# =========================
# GUARD ADMIN
# =========================
if st.session_state.get("role") != "ADMIN":
    st.error("Accès refusé. Connecte-toi en tant qu'Administrateur depuis l'accueil.")
    st.stop()

# DB open + ensure
conn = get_connection()
ensure_db(conn)

st.title(" Administrateur examens")
st.caption(f"Connecté en tant que : {st.session_state.get('user')}")
st.divider()

st.subheader(" Génération de l'EDT (par spécialité + niveau)")

col1, col2, col3, col4 = st.columns([1, 1, 1, 1])
with col1:
    start_day = st.date_input("Date de début", value=date.today())
with col2:
    nb_days = st.number_input("Nombre de jours (jours d'examens possibles)", min_value=1, max_value=30, value=10)
with col3:
    semester = st.selectbox("Semestre", ["S1", "S2"])
with col4:
    st.text_input("Capacité salle (période examen)", value="20", disabled=True)

dataset = build_boumerdes_dataset()
rooms = dataset["rooms"]
modules = dataset["modules"]

dept_list = sorted(dataset["departments"])
level_list = ["L1", "L2", "L3", "M1", "M2"]

dept = st.selectbox("Spécialité / Département", dept_list, key="dept_choice")
level = st.selectbox("Niveau", level_list, key="level_choice")

if st.button(" Générer EDT"):
    try:
        modules_filtered = [m for m in modules if getattr(m, "semester", "S1") == semester]
    except Exception:
        modules_filtered = modules

    df = generate_schedule_multisalles(rooms, modules_filtered, start_day=start_day, nb_days=int(nb_days))
    st.session_state.schedule_df = df
    st.success("EDT généré ✅")

st.divider()

df_all = st.session_state.get("schedule_df")
if df_all is None or df_all.empty:
    st.info("Clique sur **Générer** pour voir l’EDT.")
    st.stop()

df_planned = df_all[df_all["room_id"] != "UNPLANNED"].copy()
df_planned["date"] = pd.to_datetime(df_planned["start_dt"]).dt.strftime("%Y-%m-%d")
df_planned["heure"] = pd.to_datetime(df_planned["start_dt"]).dt.strftime("%H:%M")

st.subheader("📅 Affichage écran (créneau par créneau)")

df_f = df_planned[(df_planned["dept"] == dept) & (df_planned["level"] == level)].copy()
if df_f.empty:
    st.warning("Aucune donnée pour cette spécialité/niveau dans la période.")
    st.stop()

date_choice = st.selectbox("Jour", sorted(df_f["date"].unique().tolist()))
df_d = df_f[df_f["date"] == date_choice].copy()

slot_choice = st.selectbox("Créneau", sorted(df_d["heure"].unique().tolist()))
df_slot = df_d[df_d["heure"] == slot_choice].copy()

if df_slot.empty:
    st.warning("Aucun examen à ce créneau.")
    st.stop()

st.markdown(f"<h2 style='text-align:center;margin-bottom:0;'>{UNI_NAME}</h2>", unsafe_allow_html=True)
st.markdown(f"<h3 style='text-align:center;margin-top:6px;'>{FAC_NAME}</h3>", unsafe_allow_html=True)
st.markdown(
    f"<h4 style='text-align:center;margin-top:0;'>Planning Examens {semester} | {dept} | {level} | {date_choice} {slot_choice}</h4>",
    unsafe_allow_html=True
)

matrix = _build_matrix_for_slot(df_slot, level)

def col_style(col):
    if "(coef 3)" in col:
        return "background-color: #ffcccc;"
    if "(coef 2)" in col:
        return "background-color: #fff2cc;"
    if "(coef 1)" in col:
        return "background-color: #d9ead3;"
    return ""

styled = (
    matrix.style
    .set_properties(**{"text-align": "center"})
    .set_table_styles([
        {"selector": f"th.col_heading.level0.col{i}", "props": col_style(c)}
        for i, c in enumerate(matrix.columns)
    ])
)
st.dataframe(styled, use_container_width=True)

st.markdown(
    """
    <div style="margin-top:10px;">
      <b>Légende Coef :</b>
      <span style="display:inline-block;width:14px;height:14px;background:#ffcccc;border:1px solid #999;margin-left:10px;"></span> Coef 3
      <span style="display:inline-block;width:14px;height:14px;background:#fff2cc;border:1px solid #999;margin-left:10px;"></span> Coef 2
      <span style="display:inline-block;width:14px;height:14px;background:#d9ead3;border:1px solid #999;margin-left:10px;"></span> Coef 1
    </div>
    """,
    unsafe_allow_html=True
)

st.divider()
st.subheader("publier pour verification : ")

hist = get_last_versions(conn, limit=10)
if not hist.empty:
    st.caption("Dernières versions")
    st.dataframe(hist, use_container_width=True)

default_label = f"EDT {semester} - {start_day.strftime('%Y-%m-%d')} (+{int(nb_days)}j)"
label = st.text_input("Label de version", value=default_label)

col_pub, col_info = st.columns([1, 2])

with col_pub:
    if st.button("Publier l’EDT", use_container_width=True):
        try:
            version_id = publish_schedule(
                conn=conn,
                df_all=df_all,
                label=label.strip() or default_label,
                semester=semester,
                start_day=start_day,
                nb_days=int(nb_days),
            )
            st.success(f"✅ Publié ! (version_id={version_id}) — visible automatiquement chez le Vice-doyen")
            st.rerun()
        except Exception as e:
            st.error(f"Erreur publication: {e}")

with col_info:
    st.info("Une fois publié, la page Vice-doyen affichera automatiquement la dernière version `PUBLISHED`.")

st.divider()
st.subheader("📄 Export PDF (format UMMB comme ton modèle)")

pdf_week = build_week_pdf_umbb(df_all, dept, level, semester)
st.download_button(
    label="⬇️ Télécharger le PDF (Planning UMMB)",
    data=pdf_week,
    file_name=f"PLANNING_EXAM_{semester}_{dept}_{level}.pdf",
    mime="application/pdf",
)

try:
    conn.close()
except Exception:
    pass
  