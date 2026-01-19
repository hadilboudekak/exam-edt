""" import bcrypt

def hash_password(plain: str) -> str:
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(plain.encode("utf-8"), salt)
    return hashed.decode("utf-8")

def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False
 """

import hashlib
import pandas as pd

def _hash_password(p: str) -> str:
    return hashlib.sha256(p.encode("utf-8")).hexdigest()
def verify_password(plain_password: str, expected_hash: str) -> bool:
    """
    Utilisé par app.py avec st.secrets["auth"]
    """
    if not plain_password:
        return False
    return _hash_password(plain_password) == expected_hash
def authenticate(conn, username: str, password: str):
    ph = _hash_password(password)
    df = pd.read_sql("""
        SELECT id, username, role, dept_id, full_name, is_active
        FROM users
        WHERE username = ? AND password_hash = ?
        LIMIT 1
    """, conn, params=[username, ph])

    if df.empty:
        return None

    user = df.iloc[0].to_dict()
    if int(user.get("is_active", 1)) != 1:
        return None
    return user
