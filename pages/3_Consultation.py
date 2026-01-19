""" 
 """

import streamlit as st
import pandas as pd
from backend.common_ui import get_planning_df

st.set_page_config(page_title="Consultation Planning", layout="wide")

st.title("📅 Consultation du Planning")
st.caption("Accès public – Étudiants & Enseignants (sans login)")
st.divider()

# =========================
# Charger le planning réel
# =========================
df = get_planning_df().copy()

# Garder seulement les examens planifiés
df = df[df["room_id"] != "UNPLANNED"].copy()

# Formater date & heure
df["date"] = pd.to_datetime(df["start_dt"]).dt.strftime("%Y-%m-%d")
df["heure"] = pd.to_datetime(df["start_dt"]).dt.strftime("%H:%M")

# =========================
# Filtres (comme le mock)
# =========================
departements = sorted(df["dept"].unique().tolist())
dept = st.selectbox("Département :", departements)

df_dept = df[df["dept"] == dept].copy()

levels = sorted(df_dept["level"].unique().tolist())
level = st.selectbox("Formation / Niveau :", levels)

df_level = df_dept[df_dept["level"] == level].copy()

st.divider()

# =========================
# Affichage planning
# =========================
st.subheader(f"📅 Planning – {dept} / {level}")

if df_level.empty:
    st.info("Aucun planning disponible pour ce département / niveau.")
else:
    view = (
        df_level
        .sort_values(["date", "heure"])
        [["module_code", "module_name", "date", "heure", "room_name", "formation"]]
        .rename(columns={
            "module_code": "Module",
            "module_name": "Intitulé",
            "room_name": "Salle",
            "formation": "Formation"
        })
    )

    st.dataframe(view, use_container_width=True)

st.info("ℹ️ Planning généré automatiquement par l’administration.")
