"""Couche d'accès aux données (CRUD).

Toutes les fonctions reçoivent une connexion SQLite ouverte et retournent des
structures Python simples (dicts / listes de dicts). Aucune logique d'interface
ici, aucune requête SQL ailleurs que dans ce module.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any, Optional

import utils


# --------------------------------------------------------------------------- #
# Utilisateurs
# --------------------------------------------------------------------------- #
def get_user_by_credentials(conn: sqlite3.Connection, email: str,
                            code: str) -> Optional[dict]:
    """Retourne l'utilisateur correspondant à (email, code) ou None."""
    row = conn.execute(
        "SELECT * FROM users WHERE email = ? AND code = ?",
        (email.strip().lower(), code.strip()),
    ).fetchone()
    return dict(row) if row else None


def get_user(conn: sqlite3.Connection, user_id: int) -> Optional[dict]:
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return dict(row) if row else None


def email_exists(conn: sqlite3.Connection, email: str,
                 exclude_id: Optional[int] = None) -> bool:
    """Indique si un e-mail est déjà utilisé (hors `exclude_id` lors d'une édition)."""
    if exclude_id is None:
        row = conn.execute(
            "SELECT 1 FROM users WHERE email = ?", (email.strip().lower(),)
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT 1 FROM users WHERE email = ? AND id != ?",
            (email.strip().lower(), exclude_id),
        ).fetchone()
    return row is not None


def list_users(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM users ORDER BY role DESC, email ASC"
    ).fetchall()
    return [dict(r) for r in rows]


def create_user(conn: sqlite3.Connection, email: str, code: str, nom: str,
                prenom: str, role: str, quota: int) -> int:
    """Crée un utilisateur et retourne son id."""
    cur = conn.execute(
        """INSERT INTO users (email, code, nom, prenom, role, quota, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (email.strip().lower(), code.strip(), nom.strip(), prenom.strip(),
         role, int(quota), utils.utc_now_iso()),
    )
    conn.commit()
    return cur.lastrowid


def update_user(conn: sqlite3.Connection, user_id: int, *, email: str, code: str,
                nom: str, prenom: str, role: str, quota: int) -> None:
    conn.execute(
        """UPDATE users
              SET email = ?, code = ?, nom = ?, prenom = ?, role = ?, quota = ?
            WHERE id = ?""",
        (email.strip().lower(), code.strip(), nom.strip(), prenom.strip(),
         role, int(quota), user_id),
    )
    conn.commit()


def delete_user(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()


def count_admins(conn: sqlite3.Connection) -> int:
    return conn.execute(
        "SELECT COUNT(*) AS n FROM users WHERE role = 'admin'"
    ).fetchone()["n"]


# --------------------------------------------------------------------------- #
# Modèle de questionnaire : étapes & questions
# --------------------------------------------------------------------------- #
def list_steps(conn: sqlite3.Connection) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM steps ORDER BY position ASC, id ASC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_step(conn: sqlite3.Connection, step_id: int) -> Optional[dict]:
    row = conn.execute("SELECT * FROM steps WHERE id = ?", (step_id,)).fetchone()
    return dict(row) if row else None


def create_step(conn: sqlite3.Connection, label: str, position: int) -> int:
    cur = conn.execute(
        "INSERT INTO steps (label, position) VALUES (?, ?)",
        (label.strip(), int(position)),
    )
    conn.commit()
    return cur.lastrowid


def update_step(conn: sqlite3.Connection, step_id: int, label: str,
                position: int) -> None:
    conn.execute(
        "UPDATE steps SET label = ?, position = ? WHERE id = ?",
        (label.strip(), int(position), step_id),
    )
    conn.commit()


def delete_step(conn: sqlite3.Connection, step_id: int) -> None:
    """Supprime une étape (cascade SQL sur ses questions)."""
    conn.execute("DELETE FROM steps WHERE id = ?", (step_id,))
    conn.commit()


def list_questions(conn: sqlite3.Connection,
                   step_id: Optional[int] = None) -> list[dict]:
    """Liste les questions (toutes, ou d'une étape), options JSON décodées.

    Chaque dict contient en plus `answers_list` (liste Python des options).
    """
    if step_id is None:
        rows = conn.execute(
            "SELECT * FROM questions ORDER BY step_id, position ASC, id ASC"
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM questions WHERE step_id = ? ORDER BY position ASC, id ASC",
            (step_id,),
        ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        d["answers_list"] = _decode_answers(d.get("answers"))
        result.append(d)
    return result


def get_question(conn: sqlite3.Connection, question_id: int) -> Optional[dict]:
    row = conn.execute(
        "SELECT * FROM questions WHERE id = ?", (question_id,)
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    d["answers_list"] = _decode_answers(d.get("answers"))
    return d


def create_question(conn: sqlite3.Connection, step_id: int, label: str,
                    qtype: str, answers: list[str], is_mandatory: bool,
                    position: int) -> int:
    cur = conn.execute(
        """INSERT INTO questions
               (step_id, label, type, answers, is_mandatory, position)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (step_id, label.strip(), qtype,
         json.dumps(answers, ensure_ascii=False),
         1 if is_mandatory else 0, int(position)),
    )
    conn.commit()
    return cur.lastrowid


def update_question(conn: sqlite3.Connection, question_id: int, *, step_id: int,
                    label: str, qtype: str, answers: list[str],
                    is_mandatory: bool, position: int) -> None:
    conn.execute(
        """UPDATE questions
              SET step_id = ?, label = ?, type = ?, answers = ?,
                  is_mandatory = ?, position = ?
            WHERE id = ?""",
        (step_id, label.strip(), qtype,
         json.dumps(answers, ensure_ascii=False),
         1 if is_mandatory else 0, int(position), question_id),
    )
    conn.commit()


def delete_question(conn: sqlite3.Connection, question_id: int) -> None:
    conn.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    conn.commit()


def _decode_answers(raw: Any) -> list[str]:
    """Décode le champ JSON `answers` en liste Python, robuste aux valeurs nulles."""
    if not raw:
        return []
    try:
        value = json.loads(raw)
        return list(value) if isinstance(value, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


# --------------------------------------------------------------------------- #
# Questionnaires & réponses
# --------------------------------------------------------------------------- #
def list_questionnaires_for_user(conn: sqlite3.Connection,
                                 user_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM questionnaires WHERE user_id = ? ORDER BY created_at DESC, id DESC",
        (user_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def list_all_questionnaires(conn: sqlite3.Connection) -> list[dict]:
    """Liste tous les questionnaires avec l'e-mail de l'utilisateur (jointure)."""
    rows = conn.execute(
        """SELECT q.*, u.email AS user_email
             FROM questionnaires q
             JOIN users u ON u.id = q.user_id
         ORDER BY q.created_at DESC, q.id DESC"""
    ).fetchall()
    return [dict(r) for r in rows]


def count_questionnaires_for_user(conn: sqlite3.Connection, user_id: int) -> int:
    return conn.execute(
        "SELECT COUNT(*) AS n FROM questionnaires WHERE user_id = ?", (user_id,)
    ).fetchone()["n"]


def get_questionnaire(conn: sqlite3.Connection,
                      questionnaire_id: int) -> Optional[dict]:
    row = conn.execute(
        "SELECT * FROM questionnaires WHERE id = ?", (questionnaire_id,)
    ).fetchone()
    return dict(row) if row else None


def create_questionnaire(conn: sqlite3.Connection, user_id: int) -> int:
    now = utils.utc_now_iso()
    cur = conn.execute(
        """INSERT INTO questionnaires
               (user_id, status, current_step, created_at, updated_at)
           VALUES (?, 'ongoing', 0, ?, ?)""",
        (user_id, now, now),
    )
    conn.commit()
    return cur.lastrowid


def update_questionnaire_progress(conn: sqlite3.Connection, questionnaire_id: int,
                                  current_step: int) -> None:
    conn.execute(
        "UPDATE questionnaires SET current_step = ?, updated_at = ? WHERE id = ?",
        (int(current_step), utils.utc_now_iso(), questionnaire_id),
    )
    conn.commit()


def submit_questionnaire(conn: sqlite3.Connection,
                         questionnaire_id: int) -> None:
    now = utils.utc_now_iso()
    conn.execute(
        """UPDATE questionnaires
              SET status = 'submitted', submitted_at = ?, updated_at = ?
            WHERE id = ?""",
        (now, now, questionnaire_id),
    )
    conn.commit()


def delete_questionnaire(conn: sqlite3.Connection,
                         questionnaire_id: int) -> None:
    """Supprime un questionnaire (cascade SQL sur ses réponses)."""
    conn.execute("DELETE FROM questionnaires WHERE id = ?", (questionnaire_id,))
    conn.commit()


def get_answers_map(conn: sqlite3.Connection,
                    questionnaire_id: int) -> dict[int, str]:
    """Retourne {question_id: value} pour un questionnaire (pré-remplissage)."""
    rows = conn.execute(
        "SELECT question_id, value FROM answers WHERE questionnaire_id = ?",
        (questionnaire_id,),
    ).fetchall()
    return {r["question_id"]: r["value"] for r in rows}


def upsert_answer(conn: sqlite3.Connection, questionnaire_id: int,
                  question_id: int, value: str) -> None:
    """Insère ou met à jour la réponse d'une (question, questionnaire)."""
    conn.execute(
        """INSERT INTO answers (questionnaire_id, question_id, value)
           VALUES (?, ?, ?)
           ON CONFLICT(questionnaire_id, question_id)
           DO UPDATE SET value = excluded.value""",
        (questionnaire_id, question_id, value),
    )
    conn.commit()
