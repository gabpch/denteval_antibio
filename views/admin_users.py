"""Admin — création et édition des utilisateurs."""
from __future__ import annotations

import pandas as pd
import streamlit as st

import database
import models
import utils

ROLES = ["user", "admin"]


def render() -> None:
    st.title("👥 Gestion des utilisateurs")

    conn = database.get_connection()
    try:
        _create_user_section(conn)
        st.divider()
        _list_and_edit_section(conn)
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Création
# --------------------------------------------------------------------------- #
def _create_user_section(conn) -> None:
    st.subheader("Créer un utilisateur")

    # Code pré-rempli aléatoirement, régénérable, modifiable.
    if "new_user_code" not in st.session_state:
        st.session_state["new_user_code"] = utils.generate_code()

    # Le bouton de régénération est hors formulaire (effet immédiat).
    cols = st.columns([1, 3])
    if cols[0].button("🎲 Régénérer le code"):
        st.session_state["new_user_code"] = utils.generate_code()
        st.rerun()

    with st.form("create_user"):
        email = st.text_input("E-mail *")
        code = st.text_input("Code à 6 chiffres *",
                             value=st.session_state["new_user_code"], max_chars=6)
        c1, c2 = st.columns(2)
        nom = c1.text_input("Nom")
        prenom = c2.text_input("Prénom")
        c3, c4 = st.columns(2)
        role = c3.selectbox("Rôle", ROLES)
        quota = c4.number_input("Quota", min_value=0, value=10, step=1)

        if st.form_submit_button("Créer l'utilisateur", type="primary"):
            _handle_create(conn, email, code, nom, prenom, role, int(quota))


def _handle_create(conn, email, code, nom, prenom, role, quota) -> None:
    if not utils.is_valid_email(email):
        st.error("Adresse e-mail invalide.")
        return
    if not utils.is_valid_code(code):
        st.error("Le code doit comporter exactement 6 chiffres.")
        return
    if models.email_exists(conn, email):
        st.error("Cet e-mail est déjà utilisé.")
        return

    models.create_user(conn, email, code, nom, prenom, role, quota)
    st.success(f"Utilisateur créé. **Code à communiquer : `{code}`** "
               f"(e-mail : {email.strip().lower()})")
    # Prépare un nouveau code pour la création suivante.
    st.session_state["new_user_code"] = utils.generate_code()


# --------------------------------------------------------------------------- #
# Liste & édition
# --------------------------------------------------------------------------- #
def _list_and_edit_section(conn) -> None:
    st.subheader("Utilisateurs existants")
    users = models.list_users(conn)
    if not users:
        st.info("Aucun utilisateur.")
        return

    df = pd.DataFrame(users)[
        ["id", "email", "code", "nom", "prenom", "role", "quota", "created_at"]
    ]
    st.dataframe(df, width="stretch", hide_index=True)

    st.markdown("#### Modifier un utilisateur")
    options = {f"#{u['id']} — {u['email']} ({u['role']})": u["id"] for u in users}
    selected = st.selectbox("Sélectionner", list(options.keys()))
    user_id = options[selected]
    user = models.get_user(conn, user_id)
    _edit_user_form(conn, user)


def _edit_user_form(conn, user: dict) -> None:
    # Affiche un éventuel code régénéré au tour précédent.
    if msg := st.session_state.pop("last_regen_msg", None):
        st.success(msg)

    with st.form(f"edit_user_{user['id']}"):
        email = st.text_input("E-mail", value=user["email"])
        c0, c1 = st.columns([3, 1])
        code = c0.text_input("Code", value=user["code"], max_chars=6)
        regen = c1.form_submit_button("🎲 Nouveau code")
        cc1, cc2 = st.columns(2)
        nom = cc1.text_input("Nom", value=user["nom"] or "")
        prenom = cc2.text_input("Prénom", value=user["prenom"] or "")
        cc3, cc4 = st.columns(2)
        role = cc3.selectbox("Rôle", ROLES, index=ROLES.index(user["role"]))
        quota = cc4.number_input("Quota", min_value=0, value=user["quota"],
                                 step=1)
        c_save, c_del = st.columns(2)
        save = c_save.form_submit_button("Enregistrer", type="primary")
        delete = c_del.form_submit_button("🗑️ Supprimer")

    if regen:
        # Régénère et enregistre immédiatement le nouveau code.
        new_code = utils.generate_code()
        models.update_user(
            conn, user["id"], email=user["email"], code=new_code,
            nom=user["nom"] or "", prenom=user["prenom"] or "",
            role=user["role"], quota=user["quota"],
        )
        st.session_state["last_regen_msg"] = (
            f"Nouveau code pour {user['email']} : `{new_code}`"
        )
        st.rerun()

    if save:
        if not utils.is_valid_email(email):
            st.error("Adresse e-mail invalide.")
            return
        if not utils.is_valid_code(code):
            st.error("Le code doit comporter exactement 6 chiffres.")
            return
        if models.email_exists(conn, email, exclude_id=user["id"]):
            st.error("Cet e-mail est déjà utilisé par un autre compte.")
            return
        models.update_user(conn, user["id"], email=email, code=code, nom=nom,
                           prenom=prenom, role=role, quota=int(quota))
        st.success("Utilisateur mis à jour.")
        st.rerun()

    if delete:
        # Empêche la suppression du dernier admin.
        if user["role"] == "admin" and models.count_admins(conn) <= 1:
            st.error("Impossible de supprimer le dernier administrateur.")
            return
        models.delete_user(conn, user["id"])
        st.success("Utilisateur supprimé (ses questionnaires aussi, en cascade).")
        st.rerun()
