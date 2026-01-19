import streamlit as st
from backend.auth import authenticate

from backend.db import get_connection
from backend.schema import init_db
import pandas as pd

import streamlit as st
import base64

st.set_page_config(page_title="EDT Examens", layout="wide")


def set_background(image_path):
    with open(image_path, "rb") as image_file:
        encoded = base64.b64encode(image_file.read()).decode()

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: url("data:image/jpg;base64,{encoded}");
            background-size: cover;
            background-position: center;
            background-repeat: no-repeat;
        }}
        </style>
        """,
        unsafe_allow_html=True
    )

# 👉 ACTIVER BACKGROUND
set_background("image/umbb.jpg")

conn = get_connection()
init_db(conn)
conn.close()

st.set_page_config(page_title="EDT Examens", layout="wide")

# ---------------- Session state ----------------
if "role" not in st.session_state:
    st.session_state.role = None  # None / "ADMIN" / "CHEF" / "VICE"
if "user" not in st.session_state:
    st.session_state.user = None
if "dept_id" not in st.session_state:
    st.session_state.dept_id = None
if "dept_name" not in st.session_state:
    st.session_state.dept_name = None


st.title(" Bienvenue a UMBB")
st.title(" Emploi de temps des examens de faculte de science")


st.markdown(
    """
    <div style="
        background-color: rgba(255,255,255,0.85);
        padding: 30px;
        border-radius: 15px;
        max-width: 800px;
        margin: auto;
    ">
        <h2 style="text-align:center;">Bienvenue</h2>
        <p style="text-align:center;">
        Faculté des Sciences – Université M’Hamed Bougara
        </p>
    </div>
    """,
    unsafe_allow_html=True
)


st.divider()
st.subheader("🔐 LOGIN ")

# ---------------- Login form ----------------
role_choice = st.selectbox("Rôle", ["Administrateur", "Chef de département", "Vice-doyen/Doyen"])
username = st.text_input("Nom d'utilisateur")
password = st.text_input("Mot de passe", type="password")

AUTH = st.secrets["auth"]
def get_dept_info_by_username(conn, username: str):
    df = pd.read_sql("""
        SELECT d.id AS dept_id, d.nom AS dept_name
        FROM users u
        JOIN departements d ON d.id = u.dept_id
        WHERE u.username = ? AND u.role = 'CHEF'
        LIMIT 1
    """, conn, params=[username])
    if df.empty:
        return None, None
    return int(df.iloc[0]["dept_id"]), str(df.iloc[0]["dept_name"])

def login_and_redirect(role_label: str, u: str, p: str) -> bool:
    role_map = {
        "Administrateur": ("ADMIN", "pages/1_Administrateur.py"),
        "Chef de département": ("CHEF", "pages/2_Chef_de_departement.py"),
        "Vice-doyen/Doyen": ("VICE_DOYEN", "pages/4_Vice_Doyen_Doyen.py"),
    }

    wanted_role, page_path = role_map[role_label]

    conn = get_connection()
    init_db(conn)  # safe
    user = authenticate(conn, u.strip(), p)

    if not user:
        conn.close()
        return False

    # check role
    if user["role"] != wanted_role:
        conn.close()
        return False

    # dept_name (pour CHEF)
    dept_name = None
    if user["role"] == "CHEF" and user.get("dept_id") is not None:
        df = pd.read_sql("SELECT nom FROM departements WHERE id=?", conn, params=[user["dept_id"]])
        if not df.empty:
            dept_name = df.iloc[0]["nom"]

    conn.close()

    st.session_state.role = user["role"]
    st.session_state.user = user["username"]
    st.session_state.dept_id = user.get("dept_id")
    st.session_state.dept_name = dept_name

    st.switch_page(page_path)
    return True



col1, col2 = st.columns(2)

with col1:
    if st.button("Se connecter"):
        ok = login_and_redirect(role_choice, username, password)
        if not ok:
            st.error("Mot de passe ou identifiant incorrect !")

with col2:
    if st.button("Se déconnecter"):
        st.session_state.role = None
        st.session_state.user = None
        st.info("Déconnecté.")
        st.session_state.dept_id = None
        st.session_state.dept_name = None

# ---------------- Public access ----------------
st.divider()
st.subheader(" Accès Étudiant / Professeur")
if st.button(" Aller à la page Consultation"):
    st.switch_page("pages/3_Consultation.py")

st.caption("Astuce: si tu es staff, connecte-toi et tu seras redirigé automatiquement.")
