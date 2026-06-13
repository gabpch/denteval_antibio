"""Formulaire du questionnaire en N étapes (création / reprise / consultation).

Les étapes et questions sont lues dynamiquement en base : toute modification du
modèle par l'admin se reflète ici.
"""
from __future__ import annotations

from datetime import date, datetime

import streamlit as st

import auth
import database
import models
import utils


def render() -> None:
    questionnaire_id = st.session_state.get("active_questionnaire")
    read_only = st.session_state.get("questionnaire_read_only", False)

    if questionnaire_id is None:
        st.warning("Aucun questionnaire sélectionné.")
        _back_button()
        return

    conn = database.get_connection()
    try:
        questionnaire = models.get_questionnaire(conn, questionnaire_id)
        if questionnaire is None:
            st.error("Questionnaire introuvable.")
            _back_button()
            return

        # Contrôle d'accès : un utilisateur ne voit que ses propres questionnaires.
        user = auth.current_user()
        if not auth.is_admin() and questionnaire["user_id"] != user["id"]:
            st.error("Accès refusé : ce questionnaire ne vous appartient pas.")
            _back_button()
            return

        steps = models.list_steps(conn)
        answers_map = models.get_answers_map(conn, questionnaire_id)
    finally:
        conn.close()

    if not steps:
        st.warning("Le modèle de questionnaire est vide. Contactez un administrateur.")
        _back_button()
        return

    # Un questionnaire soumis est toujours consulté en lecture seule.
    if questionnaire["status"] == "submitted":
        read_only = True

    if read_only:
        _render_read_only(questionnaire, steps, answers_map)
    else:
        _render_editable(questionnaire, steps, answers_map)


# --------------------------------------------------------------------------- #
# Mode édition
# --------------------------------------------------------------------------- #
def _render_editable(questionnaire: dict, steps: list[dict],
                     answers_map: dict[int, str]) -> None:
    qid = questionnaire["id"]
    n_steps = len(steps)
    # Étape courante bornée à l'intervalle valide.
    current = max(0, min(questionnaire["current_step"], n_steps - 1))
    step = steps[current]

    st.title(f"Questionnaire #{qid}")
    _progress(steps, current)

    conn = database.get_connection()
    try:
        questions = models.list_questions(conn, step["id"])
    finally:
        conn.close()

    st.subheader(f"Étape {current + 1}/{n_steps} — {step['label']}")

    # Rendu des champs de l'étape.
    for q in questions:
        _render_field(q, qid, answers_map.get(q["id"]), disabled=False)

    st.divider()
    is_last = current == n_steps - 1
    col_prev, col_spacer, col_next = st.columns([1, 2, 1])

    with col_prev:
        if st.button("⬅️ Précédent", disabled=current == 0,
                     width="stretch"):
            _save_step(qid, questions, current, advance_to=current - 1)

    with col_next:
        if is_last:
            if st.button("✅ Soumettre", type="primary",
                         width="stretch"):
                _submit(qid, steps)
        else:
            if st.button("Suivant ➡️", type="primary",
                         width="stretch"):
                _save_step(qid, questions, current, advance_to=current + 1)

    st.divider()
    if st.button("💾 Enregistrer et quitter"):
        _save_step(qid, questions, current, advance_to=current, go_home=True)


def _save_step(qid: int, questions: list[dict], current: int,
               advance_to: int, go_home: bool = False) -> None:
    """Enregistre (upsert) les réponses de l'étape puis navigue.

    Avancer (advance_to > current) ou soumettre exige que les champs
    obligatoires de l'étape soient renseignés ; reculer/enregistrer ne le
    contrôle pas (on ne perd jamais la saisie).
    """
    values = {q["id"]: _read_value(q) for q in questions}

    going_forward = advance_to > current
    if going_forward:
        missing = _missing_mandatory(questions, values)
        if missing:
            st.error("Champs obligatoires manquants : " + ", ".join(missing))
            return

    conn = database.get_connection()
    try:
        for q in questions:
            models.upsert_answer(conn, qid, q["id"], values[q["id"]])
        # On ne fait pas reculer current_step en base (garde la progression max).
        new_step = max(advance_to, 0)
        models.update_questionnaire_progress(conn, qid, new_step)
    finally:
        conn.close()

    if go_home:
        _go_home()
    else:
        st.rerun()


def _submit(qid: int, steps: list[dict]) -> None:
    """Soumet le questionnaire : enregistre la dernière étape puis verrouille.

    La soumission n'est possible qu'après avoir complété les champs
    obligatoires de TOUTES les étapes.
    """
    conn = database.get_connection()
    try:
        # 1) Enregistrer l'étape courante (la dernière).
        last_index = len(steps) - 1
        last_questions = models.list_questions(conn, steps[last_index]["id"])
        last_values = {q["id"]: _read_value(q) for q in last_questions}
        for q in last_questions:
            models.upsert_answer(conn, qid, q["id"], last_values[q["id"]])

        # 2) Vérifier les obligatoires sur l'ensemble des étapes.
        answers_map = models.get_answers_map(conn, qid)
        blocking: list[str] = []
        for idx, step in enumerate(steps):
            qs = models.list_questions(conn, step["id"])
            vals = {q["id"]: answers_map.get(q["id"], "") for q in qs}
            miss = _missing_mandatory(qs, vals)
            if miss:
                blocking.append(f"Étape {idx + 1} ({step['label']}) : "
                                + ", ".join(miss))

        if blocking:
            st.error("Soumission impossible, champs obligatoires manquants :\n\n- "
                     + "\n- ".join(blocking))
            return

        models.submit_questionnaire(conn, qid)
    finally:
        conn.close()

    st.success("Questionnaire soumis avec succès ✅")
    _go_home()


# --------------------------------------------------------------------------- #
# Mode lecture seule
# --------------------------------------------------------------------------- #
def _render_read_only(questionnaire: dict, steps: list[dict],
                      answers_map: dict[int, str]) -> None:
    qid = questionnaire["id"]
    st.title(f"Questionnaire #{qid} (lecture seule)")
    st.caption(
        f"Statut : {questionnaire['status']} · "
        f"Soumis le {utils.format_timestamp(questionnaire.get('submitted_at'))}"
    )

    conn = database.get_connection()
    try:
        for idx, step in enumerate(steps):
            st.subheader(f"Étape {idx + 1} — {step['label']}")
            questions = models.list_questions(conn, step["id"])
            for q in questions:
                value = answers_map.get(q["id"]) or "—"
                st.markdown(f"**{q['label']}**")
                st.write(value)
            st.divider()
    finally:
        conn.close()

    _back_button()


# --------------------------------------------------------------------------- #
# Rendu d'un champ selon son type
# --------------------------------------------------------------------------- #
def _field_key(question_id: int) -> str:
    qid = st.session_state.get("active_questionnaire", "x")
    return f"field_{qid}_{question_id}"


def _render_field(q: dict, questionnaire_id: int, stored: str | None,
                  disabled: bool) -> None:
    """Affiche le widget correspondant au type de la question, pré-rempli."""
    key = _field_key(q["id"])
    label = q["label"] + (" *" if q["is_mandatory"] else "")
    qtype = q["type"]

    if qtype == "number":
        # value=None laisse le champ vide si aucune réponse encore.
        default = _parse_number(stored)
        st.number_input(label, value=default, key=key, disabled=disabled,
                        step=1.0, format="%g")

    elif qtype == "select":
        options = [""] + q["answers_list"]
        index = options.index(stored) if stored in options else 0
        st.selectbox(label, options=options, index=index, key=key,
                     disabled=disabled)

    elif qtype == "date":
        default = _parse_date(stored)
        st.date_input(label, value=default, key=key, disabled=disabled,
                      format="DD/MM/YYYY")

    else:  # 'text' et tout type inconnu retombent sur un champ texte.
        st.text_input(label, value=stored or "", key=key, disabled=disabled)


def _read_value(q: dict) -> str:
    """Lit la valeur courante du widget d'une question et la convertit en str."""
    key = _field_key(q["id"])
    raw = st.session_state.get(key)
    qtype = q["type"]

    if raw is None or raw == "":
        return ""

    if qtype == "number":
        # Affiche un entier sans décimale superflue lorsque c'est rond.
        try:
            f = float(raw)
            return str(int(f)) if f.is_integer() else str(f)
        except (TypeError, ValueError):
            return str(raw)

    if qtype == "date":
        if isinstance(raw, date):
            return raw.strftime(utils.DATE_FMT)
        return str(raw)

    return str(raw).strip()


def _missing_mandatory(questions: list[dict],
                       values: dict[int, str]) -> list[str]:
    """Retourne les libellés des champs obligatoires non renseignés."""
    missing = []
    for q in questions:
        if q["is_mandatory"] and not (values.get(q["id"]) or "").strip():
            missing.append(q["label"])
    return missing


def _parse_number(stored: str | None):
    if not stored:
        return None
    try:
        f = float(stored)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return None


def _parse_date(stored: str | None):
    if not stored:
        return None
    try:
        return datetime.strptime(stored, utils.DATE_FMT).date()
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Divers
# --------------------------------------------------------------------------- #
def _progress(steps: list[dict], current: int) -> None:
    """Barre de progression + libellés des étapes."""
    n = len(steps)
    st.progress((current + 1) / n)
    chips = " ".join(
        f"**{i + 1}. {s['label']}**" if i == current else f"{i + 1}. {s['label']}"
        for i, s in enumerate(steps)
    )
    st.caption(chips)


def _back_button() -> None:
    if st.button("⬅️ Retour à mes questionnaires"):
        _go_home()


def _go_home() -> None:
    st.session_state["view"] = "home"
    st.session_state.pop("active_questionnaire", None)
    st.session_state.pop("questionnaire_read_only", None)
    st.rerun()
