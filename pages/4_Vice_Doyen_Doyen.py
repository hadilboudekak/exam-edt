""" import streamlit as st

if st.session_state.get("role") != "VICE":
    st.error("Accès refusé. Connecte-toi en tant que Vice-doyen/Doyen depuis l'accueil.")
    st.stop()

st.title("📊 Vice-doyen / Doyen")
st.caption(f"Connecté en tant que : {st.session_state.get('user')}")
import streamlit as st
import pandas as pd
from backend.common_ui import require_role, get_planning_df

require_role(["VICE"])

st.title("🎓 Vice-doyen / Doyen")
st.caption(f"Connecté en tant que : {st.session_state.get('user')}")
st.divider()

df = get_planning_df().copy()

planned = df[df["room_id"] != "UNPLANNED"].copy()
planned["date"] = pd.to_datetime(planned["start_dt"]).dt.strftime("%Y-%m-%d")

st.subheader("📌 KPIs globaux")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Examens planifiés", planned["exam_id"].nunique())
c2.metric("Salles utilisées", planned["room_id"].nunique())
c3.metric("Départements", planned["dept"].nunique())
c4.metric("Non planifiés", df[df["room_id"] == "UNPLANNED"]["module_id"].nunique())

st.divider()

st.subheader("⚠️ Conflits / Non planifiés par département")
unplanned = df[df["room_id"] == "UNPLANNED"].copy()
conf_dept = unplanned.groupby("dept").size().reset_index(name="non_planifies")
st.dataframe(conf_dept.sort_values("non_planifies", ascending=False), use_container_width=True)

st.subheader("🏫 Occupation des salles (global)")
# occupation = nb créneaux utilisés par salle
occ = planned.groupby(["room_name", "room_dept"]).agg(
    slots=("start_dt", "nunique"),
    moyenne=("students_assigned", "mean")
).reset_index()
st.dataframe(occ.sort_values("slots", ascending=False), use_container_width=True)

st.subheader("✅ Validation finale")
final_ok = st.checkbox("Je valide le planning global (final)")
final_note = st.text_area("Note finale (optionnel)")

if st.button("💾 Enregistrer la validation finale"):
    st.session_state.final_validation = {"valid": final_ok, "note": final_note}
    st.success("Validation finale enregistrée ✅")

# Option : voir validations départements (si chef a enregistré)
if "dept_validations" in st.session_state:
    st.subheader("📎 Validations des chefs de département")
    vdf = pd.DataFrame([
        {"dept": d, "valid": x["valid"], "note": x["note"]}
        for d, x in st.session_state.dept_validations.items()
    ])
    st.dataframe(vdf, use_container_width=True)
 """

import streamlit as st
import pandas as pd
from datetime import date
from backend.db import get_connection

# =========================================================
# CONFIG + (OPTIONNEL) CONTROLE ROLE
# =========================================================
st.set_page_config(page_title="Vice-Doyen / Doyen", layout="wide")

# Si tu as déjà un système de rôles:
# if st.session_state.get("role") not in ["VICE_DOYEN", "DOYEN"]:
#     st.error("Accès refusé.")
#     st.stop()

st.title(" Tableau de bord – Vice-doyen & Doyen")
st.caption("Vue stratégique + validation finale de l'emploi du temps (EDT)")

conn = get_connection()


# =========================================================
# HELPERS
# =========================================================
@st.cache_data(ttl=60)
def qdf(sql: str, params=None) -> pd.DataFrame:
    return pd.read_sql(sql, conn, params=params)


def has_time_columns() -> bool:
    # Vérifie rapidement si examens a heure_debut/heure_fin (sinon on fallback)
    try:
        df = qdf("PRAGMA table_info(examens)")
        cols = set(df["name"].tolist())
        return "heure_debut" in cols and "heure_fin" in cols
    except Exception:
        return False


def get_latest_published_version():
    # dernière version publiée par l'admin
    try:
        df = qdf("""
            SELECT id, label, created_at, status
            FROM edt_versions
            WHERE status IN ('PUBLISHED','SUBMITTED')
            ORDER BY created_at DESC
            LIMIT 1
        """)
        return None if df.empty else df.iloc[0].to_dict()
    except Exception:
        return None


def get_validation_matrix(version_id: int) -> pd.DataFrame:
    # Liste des validations par rôle et dept
    return qdf("""
        SELECT role, dept_id, status, comment, validated_at
        FROM edt_validations
        WHERE version_id = ?
        ORDER BY role, dept_id
    """, params=[version_id])


def chefs_pending(version_id: int) -> pd.DataFrame:
    # Chefs non validés (ou rejeté / pas encore)
    # Ici on suppose departements(id, nom) existe
    return qdf("""
        SELECT d.id AS dept_id, d.nom AS departement,
               COALESCE(v.status, 'PENDING') AS status,
               v.comment, v.validated_at
        FROM departements d
        LEFT JOIN edt_validations v
          ON v.dept_id = d.id
         AND v.version_id = ?
         AND v.role = 'CHEF'
        WHERE COALESCE(v.status, 'PENDING') <> 'APPROVED'
        ORDER BY d.nom
    """, params=[version_id])


def upsert_validation(version_id: int, role: str, status: str, comment: str = None, dept_id: int = None):
    # Upsert "simple" (SQLite-style). Si Postgres -> utilise ON CONFLICT.
    # Ici: on supprime l'existant puis insert (robuste et clair).
    conn.execute("""
        DELETE FROM edt_validations
        WHERE version_id = ? AND role = ? AND COALESCE(dept_id, -1) = COALESCE(?, -1)
    """, (version_id, role, dept_id))
    conn.execute("""
        INSERT INTO edt_validations(version_id, role, dept_id, status, comment, validated_at)
        VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
    """, (version_id, role, dept_id, status, comment))
    conn.commit()
    st.cache_data.clear()


# =========================================================
# FILTRES (global)
# =========================================================
with st.expander("🎛️ Filtres", expanded=True):
    colf1, colf2, colf3 = st.columns([1, 1, 2])

    min_date_df = qdf("SELECT MIN(date) AS dmin, MAX(date) AS dmax FROM examens")
    dmin = pd.to_datetime(min_date_df["dmin"][0]).date() if pd.notna(min_date_df["dmin"][0]) else date.today()
    dmax = pd.to_datetime(min_date_df["dmax"][0]).date() if pd.notna(min_date_df["dmax"][0]) else date.today()

    start_date = colf1.date_input("Date début", value=dmin)
    end_date = colf2.date_input("Date fin", value=dmax)

    dept_df = qdf("SELECT id, nom FROM departements ORDER BY nom")
    dept_map = {"Tous": None}
    for _, r in dept_df.iterrows():
        dept_map[r["nom"]] = int(r["id"])
    dept_choice = colf3.selectbox("Département", list(dept_map.keys()), index=0)
    dept_id = dept_map[dept_choice]

st.divider()


# =========================================================
# ONGLET UI
# =========================================================
tab_kpi, tab_salles, tab_conflits, tab_surv, tab_validation = st.tabs(
    ["📊 KPIs", "🏫 Salles", "⚠️ Conflits", "👨‍🏫 Surveillance", "✅ Validation EDT"]
)

# =========================================================
# KPIs
# =========================================================
with tab_kpi:
    st.subheader("📊 Indicateurs globaux")

    c1, c2, c3, c4 = st.columns(4)

    # KPIs simples (scopés par dates + dept si possible)
    # NB: dept filtre via modules->formations->departements
    params = [start_date, end_date]
    dept_join = ""
    dept_where = ""
    if dept_id is not None:
        dept_join = """
            JOIN modules m ON e.module_id = m.id
            JOIN formations f ON m.formation_id = f.id
        """
        dept_where = " AND f.dept_id = ?"
        params.append(dept_id)

    df_exam = qdf(f"""
        SELECT COUNT(*) AS total
        FROM examens e
        {dept_join}
        WHERE e.date BETWEEN ? AND ? {dept_where}
    """, params=params)
    c1.metric("📝 Examens", int(df_exam["total"][0]))

    df_salles = qdf("SELECT COUNT(*) AS total FROM lieu_examen")
    c2.metric("🏫 Salles & Amphis", int(df_salles["total"][0]))

    df_profs = qdf("SELECT COUNT(*) AS total FROM professeurs")
    c3.metric("👨‍🏫 Professeurs", int(df_profs["total"][0]))

    df_etuds = qdf("SELECT COUNT(*) AS total FROM etudiants")
    c4.metric("🎓 Étudiants", int(df_etuds["total"][0]))

    st.info("Astuce : garde ces KPIs comme vue macro, puis utilise les onglets pour creuser.")


# =========================================================
# SALLES / OCCUPATION
# =========================================================
with tab_salles:
    st.subheader("🏫 Occupation des salles (capacité vs inscrits)")

    params = [start_date, end_date]
    dept_where = ""
    dept_join = """
        JOIN modules m ON e.module_id = m.id
        JOIN inscriptions i ON m.id = i.module_id
        JOIN lieu_examen l ON e.salle_id = l.id
        JOIN formations f ON m.formation_id = f.id
    """
    if dept_id is not None:
        dept_where = " AND f.dept_id = ?"
        params.append(dept_id)

    df_occ = qdf(f"""
        SELECT l.nom AS salle,
               l.capacite,
               COUNT(i.etudiant_id) AS nb_etudiants,
               COUNT(DISTINCT e.id) AS nb_examens
        FROM examens e
        {dept_join}
        WHERE e.date BETWEEN ? AND ? {dept_where}
        GROUP BY l.nom, l.capacite
        ORDER BY (COUNT(i.etudiant_id) * 1.0 / NULLIF(l.capacite, 0)) DESC
    """, params=params)

    if df_occ.empty:
        st.warning("Aucune donnée d’occupation pour cette période / filtre.")
    else:
        df_occ["taux_utilisation (%)"] = (
            df_occ["nb_etudiants"] / df_occ["capacite"].replace({0: None}) * 100
        ).round(2)

        st.dataframe(df_occ, use_container_width=True)
        st.bar_chart(df_occ.set_index("salle")["taux_utilisation (%)"])

        st.caption("Trié par taux d’utilisation décroissant (les salles saturées remontent en premier).")


# =========================================================
# CONFLITS
# =========================================================
with tab_conflits:
    st.subheader("⚠️ Détection de conflits")

    time_ok = has_time_columns()
    st.caption(
        "Détection plus réaliste si `heure_debut/heure_fin` existent. "
        + ("✅ Détection horaire activée." if time_ok else "⚠️ Pas d'heures, fallback par date uniquement.")
    )

    if time_ok:
        # Conflits par département: overlap dans la même salle, ou même prof (si prof_id existe)
        # 1) Salle: même salle, même date, intervalle qui overlap
        params = [start_date, end_date]
        dept_filter = ""
        if dept_id is not None:
            dept_filter = " AND f.dept_id = ?"
            params.append(dept_id)

        df_conf_salle = qdf(f"""
            SELECT d.nom AS departement,
                   COUNT(*) AS conflits_salle
            FROM examens e1
            JOIN examens e2
              ON e1.id < e2.id
             AND e1.date = e2.date
             AND e1.salle_id = e2.salle_id
             AND NOT (e1.heure_fin <= e2.heure_debut OR e2.heure_fin <= e1.heure_debut)
            JOIN modules m1 ON e1.module_id = m1.id
            JOIN formations f ON m1.formation_id = f.id
            JOIN departements d ON f.dept_id = d.id
            WHERE e1.date BETWEEN ? AND ? {dept_filter}
            GROUP BY d.nom
            ORDER BY conflits_salle DESC
        """, params=params)

        # 2) Prof: si colonne prof_id existe
        try:
            cols = set(qdf("PRAGMA table_info(examens)")["name"].tolist())
            prof_ok = "prof_id" in cols
        except Exception:
            prof_ok = False

        df_conf_prof = pd.DataFrame()
        if prof_ok:
            df_conf_prof = qdf(f"""
                SELECT d.nom AS departement,
                       COUNT(*) AS conflits_prof
                FROM examens e1
                JOIN examens e2
                  ON e1.id < e2.id
                 AND e1.date = e2.date
                 AND e1.prof_id = e2.prof_id
                 AND e1.prof_id IS NOT NULL
                 AND NOT (e1.heure_fin <= e2.heure_debut OR e2.heure_fin <= e1.heure_debut)
                JOIN modules m1 ON e1.module_id = m1.id
                JOIN formations f ON m1.formation_id = f.id
                JOIN departements d ON f.dept_id = d.id
                WHERE e1.date BETWEEN ? AND ? {dept_filter}
                GROUP BY d.nom
                ORDER BY conflits_prof DESC
            """, params=params)

        # Merge affichage
        if df_conf_salle.empty and df_conf_prof.empty:
            st.success("✅ Aucun conflit détecté pour les règles activées.")
        else:
            df_merge = df_conf_salle.merge(df_conf_prof, on="departement", how="outer").fillna(0)
            df_merge["conflits_total"] = df_merge.get("conflits_salle", 0) + df_merge.get("conflits_prof", 0)
            df_merge = df_merge.sort_values("conflits_total", ascending=False)

            st.dataframe(df_merge, use_container_width=True)
            st.bar_chart(df_merge.set_index("departement")["conflits_total"])

    else:
        # Fallback: conflits par date uniquement (comme ton code, mais corrigé sur dept)
        params = [start_date, end_date]
        dept_filter = ""
        if dept_id is not None:
            dept_filter = " AND f.dept_id = ?"
            params.append(dept_id)

        df_conf = qdf(f"""
            SELECT d.nom AS departement, COUNT(*) AS conflits
            FROM examens e1
            JOIN examens e2
              ON e1.date = e2.date
             AND e1.id < e2.id
            JOIN modules m1 ON e1.module_id = m1.id
            JOIN formations f ON m1.formation_id = f.id
            JOIN departements d ON f.dept_id = d.id
            WHERE e1.date BETWEEN ? AND ? {dept_filter}
            GROUP BY d.nom
            ORDER BY conflits DESC
        """, params=params)

        if df_conf.empty:
            st.success("✅ Aucun conflit détecté")
        else:
            st.dataframe(df_conf, use_container_width=True)
            st.bar_chart(df_conf.set_index("departement")["conflits"])


# =========================================================
# SURVEILLANCE
# =========================================================
with tab_surv:
    st.subheader("👨‍🏫 Charge de surveillance (par professeur)")

    # NB: si surveillances.examen_id existe, on peut filtrer par période via examens.date
    df_surv = qdf("""
        SELECT p.nom,
               COUNT(s.examen_id) AS nb_surveillances
        FROM professeurs p
        LEFT JOIN surveillances s ON p.id = s.prof_id
        GROUP BY p.nom
        ORDER BY nb_surveillances DESC, p.nom
    """)

    st.dataframe(df_surv, use_container_width=True)
    st.bar_chart(df_surv.set_index("nom")["nb_surveillances"])


# =========================================================
# VALIDATION FINALE EDT (WORKFLOW)
# =========================================================
with tab_validation:
    st.subheader("✅ Validation finale de l'emploi du temps (workflow)")

    version = get_latest_published_version()
    if not version:
        st.warning("Aucune version d’EDT publiée/soumise n’a été trouvée (table `edt_versions`).")
    else:
        st.markdown(
            f"""
            **Version détectée :** `{version['label']}`  
            **Statut :** `{version['status']}`  
            **Créée le :** `{version['created_at']}`
            """
        )

        st.divider()
        st.markdown("### 1) Statut des validations")

        # Chefs en attente
        pending = chefs_pending(version["id"])
        if pending.empty:
            st.success("✅ Tous les chefs de départements ont validé. Le Vice-doyen/Doyen peut finaliser.")
            chefs_ok = True
        else:
            st.warning("⏳ Validation chefs incomplète. Impossible de finaliser tant que tous les chefs n’ont pas approuvé.")
            st.dataframe(pending, use_container_width=True)
            chefs_ok = False

        st.divider()
        st.markdown("### 2) Historique des validations (toutes rôles)")
        matrix = get_validation_matrix(version["id"])
        if matrix.empty:
            st.info("Aucune validation enregistrée pour cette version.")
        else:
            st.dataframe(matrix, use_container_width=True)

        st.divider()
        st.markdown("### 3) Action Vice-doyen / Doyen")

        colA, colB = st.columns([1, 1])

        with colA:
            can_approve = chefs_ok
            if st.button("✅ Valider définitivement l’EDT", disabled=not can_approve, use_container_width=True):
                upsert_validation(
                    version_id=version["id"],
                    role="VICE_DOYEN",
                    status="APPROVED",
                    comment="Validation finale."
                )
                # Optionnel: mettre à jour la version EDT
                try:
                    conn.execute("UPDATE edt_versions SET status='APPROVED' WHERE id=?", (version["id"],))
                    conn.commit()
                except Exception:
                    pass
                st.success("EDT validé définitivement ✅")

        with colB:
            comment = st.text_area("📝 Motif de rejet (obligatoire)", placeholder="Ex: conflit salle A12 le 22/01, chevauchement horaire…")
            if st.button("❌ Rejeter et renvoyer à l’Admin", use_container_width=True):
                if not comment.strip():
                    st.error("Le commentaire est obligatoire pour un rejet.")
                else:
                    upsert_validation(
                        version_id=version["id"],
                        role="VICE_DOYEN",
                        status="REJECTED",
                        comment=comment.strip()
                    )
                    # Optionnel: statut de version
                    try:
                        conn.execute("UPDATE edt_versions SET status='REJECTED' WHERE id=?", (version["id"],))
                        conn.commit()
                    except Exception:
                        pass
                    st.error("EDT rejeté ❌ – Renvoyé à l’Admin avec commentaire.")

        st.caption("Règle: le Vice-doyen/Doyen ne finalise que si tous les Chefs ont approuvé. Le rejet exige un commentaire.")


# =========================================================
# CLEANUP
# =========================================================
try:
    conn.close()
except Exception:
    pass


# =========================================================
# (OPTIONNEL) SQL MINIMAL POUR WORKFLOW
# =========================================================
# -- edt_versions: chaque génération d’EDT par l’admin
# CREATE TABLE IF NOT EXISTS edt_versions (
#   id INTEGER PRIMARY KEY AUTOINCREMENT,
#   label TEXT NOT NULL,
#   status TEXT NOT NULL DEFAULT 'SUBMITTED', -- SUBMITTED/PUBLISHED/APPROVED/REJECTED
#   created_at TIMEST_
def get_latest_published_version(conn):
    df = pd.read_sql("""
        SELECT id, label, created_at
        FROM edt_versions
        WHERE status='PUBLISHED'
        ORDER BY created_at DESC
        LIMIT 1
    """, conn)
    return None if df.empty else df.iloc[0].to_dict()

def load_edt(conn, version_id):
    return pd.read_sql("""
        SELECT module, salle, date, heure_debut, heure_fin, prof
        FROM edt_examens
        WHERE version_id=?
        ORDER BY date, heure_debut
    """, conn, params=[version_id])
