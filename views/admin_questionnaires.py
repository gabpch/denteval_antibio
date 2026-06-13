"""Admin — consultation et suppression des questionnaires de tous les users."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import database
import models
import utils


def render() -> None:
    st.title("📋 Tous les questionnaires")

    conn = database.get_connection()
    try:
        questionnaires = models.list_all_questionnaires(conn)
    finally:
        conn.close()

    if not questionnaires:
        st.info("Aucun questionnaire enregistré.")
        return

    _filters_and_table(questionnaires)
    st.divider()
    _detail_and_delete(questionnaires)


def _filters_and_table(questionnaires: list[dict]) -> None:
    # Filtres simples (utilisateur, statut).
    emails = sorted({q["user_email"] for q in questionnaires})
    c1, c2 = st.columns(2)
    email_filter = c1.multiselect("Filtrer par utilisateur", emails)
    status_filter = c2.multiselect("Filtrer par statut", ["ongoing", "submitted"])

    rows = questionnaires
    if email_filter:
        rows = [q for q in rows if q["user_email"] in email_filter]
    if status_filter:
        rows = [q for q in rows if q["status"] in status_filter]

    df = pd.DataFrame([
        {
            "ID": q["id"],
            "Utilisateur": q["user_email"],
            "Statut": q["status"],
            "Étape": q["current_step"] + 1,
            "Créé le": utils.format_timestamp(q["created_at"]),
            "Modifié le": utils.format_timestamp(q["updated_at"]),
            "Soumis le": utils.format_timestamp(q["submitted_at"]),
        }
        for q in rows
    ])
    st.dataframe(df, width="stretch", hide_index=True)
    st.caption(f"{len(rows)} questionnaire(s) affiché(s).")


def _detail_and_delete(questionnaires: list[dict]) -> None:
    st.subheader("Consulter / supprimer un questionnaire")
    options = {
        f"#{q['id']} — {q['user_email']} ({q['status']})": q["id"]
        for q in questionnaires
    }
    selected = st.selectbox("Sélectionner un questionnaire", list(options.keys()))
    qid = options[selected]

    c1, c2 = st.columns(2)
    show = c1.button("🔍 Voir le détail")
    delete = c2.button("🗑️ Supprimer", type="secondary")

    if show:
        st.session_state["admin_view_q"] = qid
    if st.session_state.get("admin_view_q") == qid:
        _render_detail(qid)

    if delete:
        st.session_state["admin_confirm_del_q"] = qid

    if st.session_state.get("admin_confirm_del_q") == qid:
        st.error(f"Confirmer la suppression du questionnaire #{qid} "
                 "et de toutes ses réponses ?")
        cc1, cc2 = st.columns(2)
        if cc1.button("Oui, supprimer définitivement"):
            conn = database.get_connection()
            try:
                models.delete_questionnaire(conn, qid)
            finally:
                conn.close()
            st.session_state.pop("admin_confirm_del_q", None)
            st.session_state.pop("admin_view_q", None)
            st.success(f"Questionnaire #{qid} supprimé.")
            st.rerun()
        if cc2.button("Annuler"):
            st.session_state.pop("admin_confirm_del_q", None)
            st.rerun()


def _render_detail(qid: int) -> None:
    """Affiche le détail (réponses par étape) en lecture seule."""
    conn = database.get_connection()
    try:
        questionnaire = models.get_questionnaire(conn, qid)
        steps = models.list_steps(conn)
        answers_map = models.get_answers_map(conn, qid)
        with st.container(border=True):
            st.markdown(f"### Détail du questionnaire #{qid}")
            st.caption(f"Statut : {questionnaire['status']}")
            for idx, step in enumerate(steps):
                st.markdown(f"**Étape {idx + 1} — {step['label']}**")
                for q in models.list_questions(conn, step["id"]):
                    value = answers_map.get(q["id"]) or "—"
                    st.write(f"- {q['label']} : **{value}**")
    finally:
        conn.close()
