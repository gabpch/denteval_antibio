"""Authentification légère : email + code à 6 chiffres.

Aucune création de compte en self-service ; les codes sont créés par l'admin et
communiqués hors application.

# TODO sécurité : le code est stocké et comparé en clair pour rester simple.
# En production, hacher le code (ex. hashlib.sha256 avec sel, ou bcrypt/argon2)
# et comparer les empreintes plutôt que les valeurs brutes.
"""
from __future__ import annotations

import streamlit as st

import database
import models


def login(email: str, code: str) -> tuple[bool, str]:
    """Tente d'authentifier (email, code).

    Retourne (succès, message). En cas de succès, l'utilisateur courant est
    stocké dans `st.session_state`. Le message d'échec ne révèle pas si l'erreur
    porte sur l'email ou sur le code.
    """
    if not email or not code:
        return False, "Veuillez renseigner l'e-mail et le code."

    conn = database.get_connection()
    try:
        user = models.get_user_by_credentials(conn, email, code)
    finally:
        conn.close()

    if user is None:
        return False, "E-mail ou code incorrect."

    set_current_user(user)
    return True, "Connexion réussie."


def set_current_user(user: dict) -> None:
    """Mémorise l'utilisateur courant (champs utiles uniquement)."""
    st.session_state["user"] = {
        "id": user["id"],
        "email": user["email"],
        "role": user["role"],
        "quota": user["quota"],
        "nom": user.get("nom"),
        "prenom": user.get("prenom"),
    }


def logout() -> None:
    """Vide complètement la session (déconnexion)."""
    st.session_state.clear()


def current_user() -> dict | None:
    return st.session_state.get("user")


def is_authenticated() -> bool:
    return st.session_state.get("user") is not None


def is_admin() -> bool:
    user = current_user()
    return bool(user) and user.get("role") == "admin"


def require_admin() -> bool:
    """Garde-fou d'accès : renvoie True si l'utilisateur courant est admin."""
    return is_admin()
