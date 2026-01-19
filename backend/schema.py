import hashlib
import pandas as pd

DEPARTEMENTS = [
    "informatique",
    "biologie",
    "mathematique",
    "science de matier",
    "science technogy",
    "medvcine",
    "geologie",
]

def _hash_password(p: str) -> str:
    return hashlib.sha256(p.encode("utf-8")).hexdigest()




def init_db(conn):
    cur = conn.cursor()

    # ---- tables de base
    cur.execute("""
    CREATE TABLE IF NOT EXISTS departements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        nom TEXT UNIQUE NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,                 -- ADMIN / CHEF / VICE_DOYEN
        dept_id INTEGER,                    -- obligatoire pour CHEF
        full_name TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        FOREIGN KEY(dept_id) REFERENCES departements(id)
    )
    """)

    # ---- workflow EDT (versions + lignes + validations)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS edt_versions (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      label TEXT NOT NULL,
      semester TEXT,
      start_day TEXT,
      nb_days INTEGER,
      status TEXT NOT NULL DEFAULT 'DRAFT',   -- DRAFT / PUBLISHED / APPROVED / REJECTED
      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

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
      role TEXT NOT NULL,              -- CHEF / VICE_DOYEN / ADMIN
      dept_id INTEGER,                 -- rempli pour CHEF
      status TEXT NOT NULL,            -- APPROVED / REJECTED
      comment TEXT,
      validated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      FOREIGN KEY(version_id) REFERENCES edt_versions(id),
      FOREIGN KEY(dept_id) REFERENCES departements(id)
    )
    """)
    


    conn.commit()


    # ---- seed departements
    for d in DEPARTEMENTS:
        cur.execute("INSERT OR IGNORE INTO departements(nom) VALUES (?)", (d,))
    conn.commit()

    # ---- seed users (mots de passe par défaut)
    # CHANGE LES MDP après (ou tu laisses pour dev)
    default_admin_pwd = _hash_password("admin123")
    default_vice_pwd = _hash_password("vice123")
    default_chef_pwd = _hash_password("chef123")

    cur.execute("""
        INSERT OR IGNORE INTO users(username, password_hash, role, dept_id, full_name)
        VALUES ('admin', ?, 'ADMIN', NULL, 'Administrateur')
    """, (default_admin_pwd,))

    cur.execute("""
        INSERT OR IGNORE INTO users(username, password_hash, role, dept_id, full_name)
        VALUES ('vice', ?, 'VICE_DOYEN', NULL, 'Vice-Doyen')
    """, (default_vice_pwd,))

    # 7 chefs: chef_informatique, chef_biology, ...
    dep_rows = cur.execute("SELECT id, nom FROM departements").fetchall()
    for dep_id, dep_name in dep_rows:
        uname = "chef_" + dep_name.replace(" ", "_")
        cur.execute("""
            INSERT OR IGNORE INTO users(username, password_hash, role, dept_id, full_name)
            VALUES (?, ?, 'CHEF', ?, ?)
        """, (uname, default_chef_pwd, dep_id, f"Chef {dep_name}"))

    conn.commit()

