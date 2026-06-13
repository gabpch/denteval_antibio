"""Admin — Dashboard (placeholder).

Les indicateurs d'analyse (taux de pertinence des prescriptions, répartition
des antibiotiques, conformité de la réévaluation, etc.) seront définis
ultérieurement. Le code est prêt à recevoir graphiques et statistiques.
"""
from __future__ import annotations

import streamlit as st

import database
import models


def render() -> None:
    st.title("📊 Dashboard")
    st.info("À venir — les indicateurs d'analyse seront ajoutés ultérieurement.")

    # Quelques chiffres bruts pour amorcer la future page d'analyse.
    conn = database.get_connection()
    try:
        questionnaires = models.list_all_questionnaires(conn)
        users = models.list_users(conn)
    finally:
        conn.close()

    total = len(questionnaires)
    submitted = sum(1 for q in questionnaires if q["status"] == "submitted")
    ongoing = total - submitted

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Utilisateurs", len(users))
    c2.metric("Questionnaires", total)
    c3.metric("Soumis", submitted)
    c4.metric("En cours", ongoing)

    st.divider()
    st.caption(
        "Emplacement réservé aux graphiques (pertinence des prescriptions, "
        "molécules les plus prescrites, conformité des réévaluations…)."
    )
