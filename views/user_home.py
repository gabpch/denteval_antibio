"""Accueil utilisateur : liste des questionnaires, quota, création/reprise."""
from __future__ import annotations

import streamlit as st

import auth
import database
import models
import utils

# Libellés et couleurs des badges de statut.
_STATUS_BADGE = {
    "ongoing": ("🟠 En cours", "orange"),
    "submitted": ("🟢 Soumis", "green"),
}


def render() -> None:
    user = auth.current_user()
    st.title("Mes questionnaires")

    conn = database.get_connection()
    try:
        questionnaires = models.list_questionnaires_for_user(conn, user["id"])
    finally:
        conn.close()

    used = len(questionnaires)
    quota = user["quota"]
    quota_reached = used >= quota

    # Bandeau quota.
    col_q, col_b = st.columns([3, 1])
    with col_q:
        st.metric("Questionnaires utilisés", f"{used} / {quota}")
        st.progress(min(used / quota, 1.0) if quota else 0.0)
    with col_b:
        st.write("")
        st.write("")
        if st.button("➕ Nouveau questionnaire", type="primary",
                     disabled=quota_reached, width="stretch"):
            _start_new_questionnaire(user["id"])

    if quota_reached:
        st.warning(
            f"Quota atteint ({quota}). Vous ne pouvez pas créer de nouveau "
            "questionnaire. Contactez un administrateur si nécessaire."
        )

    st.divider()

    if not questionnaires:
        st.info("Aucun questionnaire pour le moment. Cliquez sur "
                "« Nouveau questionnaire » pour commencer.")
        return

    for q in questionnaires:
        _render_questionnaire_row(q)


def _render_questionnaire_row(q: dict) -> None:
    """Affiche une ligne de questionnaire avec ses actions."""
    label, _ = _STATUS_BADGE.get(q["status"], (q["status"], "gray"))
    with st.container(border=True):
        cols = st.columns([2, 3, 3, 2])
        cols[0].markdown(f"**Questionnaire #{q['id']}**")
        cols[1].markdown(f"Créé&nbsp;: {utils.format_timestamp(q['created_at'])}",
                         unsafe_allow_html=True)
        cols[2].markdown(
            f"Modifié&nbsp;: {utils.format_timestamp(q['updated_at'])}",
            unsafe_allow_html=True,
        )
        cols[3].markdown(label)

        if q["status"] == "ongoing":
            if st.button("✏️ Reprendre", key=f"resume_{q['id']}"):
                _open_questionnaire(q["id"], read_only=False)
        else:
            if st.button("🔍 Consulter", key=f"view_{q['id']}"):
                _open_questionnaire(q["id"], read_only=True)


def _start_new_questionnaire(user_id: int) -> None:
    conn = database.get_connection()
    try:
        # Garde-fou serveur : on revérifie le quota au moment de créer.
        used = models.count_questionnaires_for_user(conn, user_id)
        user = models.get_user(conn, user_id)
        if used >= user["quota"]:
            st.error("Quota atteint, création impossible.")
            return
        qid = models.create_questionnaire(conn, user_id)
    finally:
        conn.close()
    _open_questionnaire(qid, read_only=False)


def _open_questionnaire(questionnaire_id: int, read_only: bool) -> None:
    st.session_state["view"] = "questionnaire"
    st.session_state["active_questionnaire"] = questionnaire_id
    st.session_state["questionnaire_read_only"] = read_only
    # Nettoie d'éventuelles valeurs de formulaire d'un précédent questionnaire.
    st.session_state.pop("form_values", None)
    st.rerun()
