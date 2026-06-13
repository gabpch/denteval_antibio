"""Connexion SQLite, création du schéma et amorçage (seed).

Ce module est volontairement le seul endroit qui connaît le chemin du fichier
de base et le contenu du schéma. Les vues n'appellent jamais SQLite directement :
elles passent par `models.py`.
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

import utils

# Emplacement du fichier de base (un seul fichier portable).
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "denteval.db"
SEED_PATH = BASE_DIR / "questionnaire.json"

# Compte admin d'amorçage. Documenté dans le README.
DEFAULT_ADMIN_EMAIL = "admin@denteval.local"
DEFAULT_ADMIN_CODE = "000000"

# Schéma SQL. ``IF NOT EXISTS`` rend l'init idempotent.
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    email       TEXT UNIQUE NOT NULL,
    code        TEXT NOT NULL,
    nom         TEXT,
    prenom      TEXT,
    role        TEXT NOT NULL DEFAULT 'user',
    quota       INTEGER NOT NULL DEFAULT 10,
    created_at  TIMESTAMP
);

CREATE TABLE IF NOT EXISTS steps (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    label       TEXT NOT NULL,
    position    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS questions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    step_id      INTEGER NOT NULL REFERENCES steps(id) ON DELETE CASCADE,
    label        TEXT NOT NULL,
    type         TEXT NOT NULL,
    answers      TEXT DEFAULT '[]',
    is_mandatory INTEGER NOT NULL DEFAULT 0,
    position     INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS questionnaires (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status        TEXT NOT NULL DEFAULT 'ongoing',
    current_step  INTEGER NOT NULL DEFAULT 0,
    created_at    TIMESTAMP,
    updated_at    TIMESTAMP,
    submitted_at  TIMESTAMP
);

CREATE TABLE IF NOT EXISTS answers (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    questionnaire_id INTEGER NOT NULL REFERENCES questionnaires(id) ON DELETE CASCADE,
    question_id      INTEGER NOT NULL REFERENCES questions(id) ON DELETE CASCADE,
    value            TEXT,
    UNIQUE(questionnaire_id, question_id)
);
"""


def get_connection() -> sqlite3.Connection:
    """Retourne une connexion SQLite avec les clés étrangères activées.

    ``check_same_thread=False`` car Streamlit peut servir depuis plusieurs
    threads ; les accès sont courts et sérialisés par requête.
    """
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> dict:
    """Crée le schéma si besoin, amorce le questionnaire et l'admin par défaut.

    Retourne un dict décrivant ce qui a été fait au premier lancement
    (utile pour afficher les identifiants admin générés).
    """
    info = {"seeded_template": False, "created_admin": False,
            "admin_email": DEFAULT_ADMIN_EMAIL, "admin_code": DEFAULT_ADMIN_CODE}
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        conn.commit()
        info["seeded_template"] = _seed_template_if_empty(conn)
        info["created_admin"] = _seed_admin_if_missing(conn)
        conn.commit()
    finally:
        conn.close()
    return info


def _seed_template_if_empty(conn: sqlite3.Connection) -> bool:
    """Insère les étapes/questions depuis questionnaire.json si la base est vide."""
    count = conn.execute("SELECT COUNT(*) AS n FROM steps").fetchone()["n"]
    if count > 0:
        return False
    if not SEED_PATH.exists():
        # Pas de fichier d'amorçage : on laisse la base vide (l'admin pourra créer).
        return False

    with open(SEED_PATH, "r", encoding="utf-8") as fh:
        data = json.load(fh)

    # Le JSON est une liste de blocs { "step": <label>, "questions": [...] }.
    for step_pos, block in enumerate(data):
        cur = conn.execute(
            "INSERT INTO steps (label, position) VALUES (?, ?)",
            (block.get("step", f"Étape {step_pos + 1}"), step_pos),
        )
        step_id = cur.lastrowid
        for q_pos, q in enumerate(block.get("questions", [])):
            answers = q.get("answers") or []
            conn.execute(
                """INSERT INTO questions
                       (step_id, label, type, answers, is_mandatory, position)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    step_id,
                    q.get("label", ""),
                    q.get("type", "text"),
                    json.dumps(answers, ensure_ascii=False),
                    1 if q.get("isMandatory") else 0,
                    q_pos,
                ),
            )
    return True


def _seed_admin_if_missing(conn: sqlite3.Connection) -> bool:
    """Crée un admin par défaut si aucun compte admin n'existe."""
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM users WHERE role = 'admin'"
    ).fetchone()
    if row["n"] > 0:
        return False
    conn.execute(
        """INSERT INTO users (email, code, nom, prenom, role, quota, created_at)
           VALUES (?, ?, ?, ?, 'admin', ?, ?)""",
        (DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_CODE, "Admin", "Système",
         9999, utils.utc_now_iso()),
    )
    return True


def reset_db() -> None:
    """Supprime le fichier de base (utilitaire de réinitialisation)."""
    if DB_PATH.exists():
        os.remove(DB_PATH)
