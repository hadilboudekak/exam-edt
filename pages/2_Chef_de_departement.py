import streamlit as st
import pandas as pd
from backend.db import get_connection

# --------- Guard ----------
if st.session_state.get("role") != "CHEF":
    st.error("Accès refusé. Connecte-toi en tant que Chef de département.")
    st.stop()

dept_name = st.session_state.get("dept_name")
dept_id = st.session_state.get("dept_id")

if not dept_name or not dept_id:
    st.error("Département du chef introuvable en session. (dept_name/dept_id manquant)")
    st.stop()

def norm(s: str) -> str:
    return (s or "").strip().lower()

st.title("Chef de département")
st.caption(f"Connecté: {st.session_state.get('user')} | Département: {dept_name}")

conn = get_connection()

# --------- récupérer dernière version publiée ----------
v = pd.read_sql("""
    SELECT id, label, semester, start_day, nb_days, status, created_at
    FROM edt_versions
    WHERE status = 'PUBLISHED'
    ORDER BY created_at DESC
    LIMIT 1
""", conn)

if v.empty:
    st.warning("Aucun EDT publié par l'admin.")
    st.stop()

version_id = int(v.iloc[0]["id"])
st.success(f"EDT: {v.iloc[0]['label']} | {v.iloc[0]['created_at']}")

# --------- charger UNIQUEMENT le département du chef ----------
df = pd.read_sql("""
    SELECT dept, level, module_name, coef, room_name, start_dt
    FROM edt_rows
    WHERE version_id = ?
""", conn, params=[version_id])

if df.empty:
    st.warning("EDT publié mais aucune ligne trouvée.")
    st.stop()

# Filtre robuste (normalisation)
df["dept_norm"] = df["dept"].astype(str).map(norm)
wanted = norm(dept_name)
df_dept = df[df["dept_norm"] == wanted].drop(columns=["dept_norm"])

if df_dept.empty:
    st.error(
        f"Aucune ligne pour ton département.\n\n"
        f"🔎 Debug: ton dept_name='{dept_name}'\n"
        f"🔎 Depts trouvés dans DB: {sorted(df['dept'].dropna().unique().tolist())}"
    )
    st.stop()

st.subheader("📅 EDT de ton département")
st.dataframe(df_dept.sort_values("start_dt"), use_container_width=True)

st.divider()

# --------- éviter validations multiples ----------
existing = pd.read_sql("""
    SELECT status, comment, validated_at
    FROM edt_validations
    WHERE version_id = ? AND role = 'CHEF' AND dept_id = ?
    ORDER BY validated_at DESC
    LIMIT 1
""", conn, params=[version_id, dept_id])

if not existing.empty:
    st.info(
        f"⚠️ Tu as déjà une validation enregistrée : "
        f"{existing.iloc[0]['status']} ({existing.iloc[0]['validated_at']})"
    )

st.subheader("✅ Validation Chef")

comment = st.text_area("Commentaire (obligatoire si rejet)")

c1, c2 = st.columns(2)
with c1:
    if st.button("✅ Valider", use_container_width=True):
        conn.execute("""
            INSERT INTO edt_validations(version_id, role, dept_id, status, comment)
            VALUES (?, 'CHEF', ?, 'APPROVED', ?)
        """, (version_id, dept_id, "Validé par Chef"))
        conn.commit()
        st.success("Validation enregistrée ")
        st.rerun()

with c2:
    if st.button(" Rejeter", use_container_width=True):
        if not comment.strip():
            st.error("Commentaire obligatoire pour rejeter.")
        else:
            conn.execute("""
                INSERT INTO edt_validations(version_id, role, dept_id, status, comment)
                VALUES (?, 'CHEF', ?, 'REJECTED', ?)
            """, (version_id, dept_id, comment.strip()))
            conn.commit()
            st.error("Rejet enregistré ❌")
            st.rerun()

try:
    conn.close()
except Exception:
    pass
