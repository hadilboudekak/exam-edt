from backend.db import get_connection

conn = get_connection()
cur = conn.cursor()

# --- Versions EDT (une génération = une version)
cur.execute("""
CREATE TABLE IF NOT EXISTS edt_versions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  label TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'DRAFT',   -- DRAFT / PUBLISHED / APPROVED / REJECTED
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

# --- Lignes d'EDT (examens générés)
cur.execute("""
CREATE TABLE IF NOT EXISTS edt_examens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  version_id INTEGER NOT NULL,
  module TEXT NOT NULL,
  salle TEXT NOT NULL,
  date TEXT NOT NULL,
  heure_debut TEXT,
  heure_fin TEXT,
  prof TEXT,
  FOREIGN KEY(version_id) REFERENCES edt_versions(id)
)
""")

# --- Validations (admin / vice-doyen)
cur.execute("""
CREATE TABLE IF NOT EXISTS edt_validations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  version_id INTEGER NOT NULL,
  role TEXT NOT NULL,         -- ADMIN / VICE_DOYEN
  status TEXT NOT NULL,       -- APPROVED / REJECTED
  comment TEXT,
  validated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(version_id) REFERENCES edt_versions(id)
)
""")

conn.commit()
conn.close()
print("✅ DB + tables créées")
