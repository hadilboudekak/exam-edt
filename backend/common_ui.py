import streamlit as st
import pandas as pd

def require_role(expected_roles: list[str]):
    role = st.session_state.get("role")
    if role not in expected_roles:
        st.error("Accès refusé.")
        st.stop()

def get_planning_df() -> pd.DataFrame:
    df = st.session_state.get("schedule_df")
    if df is None or df.empty:
        st.info("Aucun EDT disponible. Demande à l’Admin de générer l’EDT.")
        st.stop()
    return df
