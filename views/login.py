"""Écran de connexion : e-mail + code à 6 chiffres."""
from __future__ import annotations

import streamlit as st

import auth


def render() -> None:
    st.title("🦷 DentEval Antibio")
    st.caption(
        "Évaluation de la pertinence des prescriptions d'antibiothérapie "
        "et d'antibioprophylaxie en odontologie."
    )
    st.subheader("Connexion")

    with st.form("login_form"):
        email = st.text_input("E-mail", placeholder="prenom.nom@exemple.fr")
        code = st.text_input(
            "Code à 6 chiffres", max_chars=6, type="password",
            placeholder="••••••",
        )
        submitted = st.form_submit_button("Se connecter", type="primary")

    if submitted:
        ok, message = auth.login(email, code)
        if ok:
            st.success(message)
            st.rerun()
        else:
            st.error(message)

    st.info(
        "Pas de compte ? Les accès sont créés par un administrateur, "
        "qui vous communique votre code."
    )
