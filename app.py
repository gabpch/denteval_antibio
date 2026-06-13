"""DentEval Antibio — point d'entrée Streamlit + routeur.

Lancement :  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

import auth
import database
from views import (
    admin_dashboard,
    admin_questionnaires,
    admin_template,
    admin_users,
    login,
    questionnaire,
    user_home,
)

st.set_page_config(page_title="DentEval Antibio", page_icon="🦷",
                   layout="centered")


@st.cache_resource
def _bootstrap() -> dict:
    """Initialise la base une seule fois par processus (création + seed)."""
    return database.init_db()


# Vues réservées aux administrateurs.
_ADMIN_VIEWS = {
    "admin_template": admin_template.render,
    "admin_users": admin_users.render,
    "admin_questionnaires": admin_questionnaires.render,
    "admin_dashboard": admin_dashboard.render,
}
# Vues accessibles à tout utilisateur connecté.
_USER_VIEWS = {
    "home": user_home.render,
    "questionnaire": questionnaire.render,
}


def main() -> None:
    boot_info = _bootstrap()

    if not auth.is_authenticated():
        login.render()
        _show_first_run_credentials(boot_info)
        return

    _render_sidebar()
    _route()


def _route() -> None:
    """Aiguille vers la vue courante en appliquant le contrôle d'accès."""
    view = st.session_state.get("view", "home")

    # Contrôle d'accès : un non-admin ne peut atteindre aucune vue admin.
    if view in _ADMIN_VIEWS and not auth.is_admin():
        st.error("Accès refusé : vous n'avez pas les droits administrateur.")
        st.session_state["view"] = "home"
        view = "home"

    renderer = (_ADMIN_VIEWS | _USER_VIEWS).get(view)
    if renderer is None:
        st.session_state["view"] = "home"
        renderer = user_home.render
    renderer()


def _render_sidebar() -> None:
    user = auth.current_user()
    with st.sidebar:
        st.markdown("### 🦷 DentEval Antibio")
        st.caption(f"Connecté : **{user['email']}**")
        st.caption(f"Rôle : `{user['role']}`")
        st.divider()

        st.markdown("**Espace utilisateur**")
        if st.button("🏠 Mes questionnaires", width="stretch"):
            _go("home")

        if auth.is_admin():
            st.divider()
            st.markdown("**Administration**")
            if st.button("🧩 Modèle de questionnaire", width="stretch"):
                _go("admin_template")
            if st.button("👥 Utilisateurs", width="stretch"):
                _go("admin_users")
            if st.button("📋 Questionnaires", width="stretch"):
                _go("admin_questionnaires")
            if st.button("📊 Dashboard", width="stretch"):
                _go("admin_dashboard")

        st.divider()
        if st.button("🚪 Se déconnecter", width="stretch"):
            auth.logout()
            st.rerun()


def _go(view: str) -> None:
    st.session_state["view"] = view
    # On quitte un éventuel questionnaire actif en changeant de section.
    st.session_state.pop("active_questionnaire", None)
    st.session_state.pop("questionnaire_read_only", None)
    st.rerun()


def _show_first_run_credentials(boot_info: dict) -> None:
    """Au tout premier lancement, rappelle les identifiants admin d'amorçage."""
    if boot_info.get("created_admin"):
        st.warning(
            "**Premier lancement** — un compte administrateur par défaut a été "
            f"créé :\n\n- E-mail : `{boot_info['admin_email']}`\n"
            f"- Code : `{boot_info['admin_code']}`\n\n"
            "Connectez-vous, puis créez les comptes réels et modifiez/supprimez "
            "ce compte par défaut."
        )


# Streamlit exécute ce script à chaque interaction : on lance le routeur.
main()
