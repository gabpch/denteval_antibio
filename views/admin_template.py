"""Admin — gestion du modèle de questionnaire (étapes & questions)."""
from __future__ import annotations

import streamlit as st

import database
import models

# Types de question proposés à l'admin.
QUESTION_TYPES = ["number", "select", "text", "date"]


def render() -> None:
    st.title("🧩 Modèle de questionnaire")
    st.warning(
        "Modifier le modèle impacte les **nouveaux** questionnaires. "
        "Les réponses déjà saisies restent liées à leur `question_id` : une "
        "question supprimée n'apparaît plus mais ses données sont conservées."
    )

    conn = database.get_connection()
    try:
        steps = models.list_steps(conn)

        _add_step_form(conn)
        st.divider()

        if not steps:
            st.info("Aucune étape. Ajoutez-en une ci-dessus.")
            return

        for step in steps:
            _render_step_block(conn, step)
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Étapes
# --------------------------------------------------------------------------- #
def _add_step_form(conn) -> None:
    with st.expander("➕ Ajouter une étape"):
        with st.form("add_step"):
            label = st.text_input("Libellé de l'étape")
            position = st.number_input("Position", min_value=0, value=0, step=1)
            if st.form_submit_button("Ajouter l'étape", type="primary"):
                if not label.strip():
                    st.error("Le libellé est obligatoire.")
                else:
                    models.create_step(conn, label, int(position))
                    st.success("Étape ajoutée.")
                    st.rerun()


def _render_step_block(conn, step: dict) -> None:
    with st.container(border=True):
        header = f"### Étape (pos. {step['position']}) — {step['label']}"
        st.markdown(header)

        # Édition / suppression de l'étape.
        with st.expander("✏️ Modifier / supprimer cette étape"):
            with st.form(f"edit_step_{step['id']}"):
                new_label = st.text_input("Libellé", value=step["label"])
                new_pos = st.number_input(
                    "Position", min_value=0, value=step["position"], step=1,
                    key=f"pos_step_{step['id']}",
                )
                c1, c2 = st.columns(2)
                save = c1.form_submit_button("Enregistrer", type="primary")
                delete = c2.form_submit_button("🗑️ Supprimer l'étape")
            if save:
                if not new_label.strip():
                    st.error("Le libellé est obligatoire.")
                else:
                    models.update_step(conn, step["id"], new_label, int(new_pos))
                    st.success("Étape mise à jour.")
                    st.rerun()
            if delete:
                _confirm_delete_step(step["id"])

        # Confirmation de suppression (hors formulaire).
        if st.session_state.get("confirm_del_step") == step["id"]:
            st.error("Confirmer la suppression de l'étape et de **toutes** "
                     "ses questions ?")
            cc1, cc2 = st.columns(2)
            if cc1.button("Oui, supprimer", key=f"do_del_step_{step['id']}"):
                models.delete_step(conn, step["id"])
                st.session_state.pop("confirm_del_step", None)
                st.success("Étape supprimée.")
                st.rerun()
            if cc2.button("Annuler", key=f"cancel_del_step_{step['id']}"):
                st.session_state.pop("confirm_del_step", None)
                st.rerun()

        # Questions de l'étape.
        questions = models.list_questions(conn, step["id"])
        if questions:
            for q in questions:
                _render_question_row(conn, q)
        else:
            st.caption("_Aucune question dans cette étape._")

        _add_question_form(conn, step["id"])


def _confirm_delete_step(step_id: int) -> None:
    st.session_state["confirm_del_step"] = step_id
    st.rerun()


# --------------------------------------------------------------------------- #
# Questions
# --------------------------------------------------------------------------- #
def _render_question_row(conn, q: dict) -> None:
    mand = " · *obligatoire*" if q["is_mandatory"] else ""
    with st.expander(f"❓ [{q['type']}] {q['label']}{mand} (pos. {q['position']})"):
        with st.form(f"edit_q_{q['id']}"):
            label = st.text_input("Libellé", value=q["label"])
            qtype = st.selectbox(
                "Type", QUESTION_TYPES,
                index=QUESTION_TYPES.index(q["type"])
                if q["type"] in QUESTION_TYPES else 2,
            )
            answers_text = st.text_area(
                "Options (une par ligne, pour le type 'select')",
                value="\n".join(q["answers_list"]),
                help="Ignoré pour les types autres que 'select'.",
            )
            is_mandatory = st.checkbox("Obligatoire",
                                       value=bool(q["is_mandatory"]))
            position = st.number_input("Position", min_value=0,
                                       value=q["position"], step=1)
            c1, c2 = st.columns(2)
            save = c1.form_submit_button("Enregistrer", type="primary")
            delete = c2.form_submit_button("🗑️ Supprimer la question")

        if save:
            if not label.strip():
                st.error("Le libellé est obligatoire.")
            else:
                answers = _parse_options(answers_text)
                models.update_question(
                    conn, q["id"], step_id=q["step_id"], label=label,
                    qtype=qtype, answers=answers, is_mandatory=is_mandatory,
                    position=int(position),
                )
                st.success("Question mise à jour.")
                st.rerun()
        if delete:
            models.delete_question(conn, q["id"])
            st.success("Question supprimée.")
            st.rerun()


def _add_question_form(conn, step_id: int) -> None:
    with st.expander("➕ Ajouter une question à cette étape"):
        with st.form(f"add_q_{step_id}"):
            label = st.text_input("Libellé", key=f"add_q_label_{step_id}")
            qtype = st.selectbox("Type", QUESTION_TYPES, key=f"add_q_type_{step_id}")
            answers_text = st.text_area(
                "Options (une par ligne, pour le type 'select')",
                key=f"add_q_ans_{step_id}",
            )
            is_mandatory = st.checkbox("Obligatoire", key=f"add_q_mand_{step_id}")
            position = st.number_input("Position", min_value=0, value=0, step=1,
                                       key=f"add_q_pos_{step_id}")
            if st.form_submit_button("Ajouter la question", type="primary"):
                if not label.strip():
                    st.error("Le libellé est obligatoire.")
                else:
                    answers = _parse_options(answers_text)
                    models.create_question(
                        conn, step_id, label, qtype, answers,
                        is_mandatory, int(position),
                    )
                    st.success("Question ajoutée.")
                    st.rerun()


def _parse_options(text: str) -> list[str]:
    """Transforme un bloc de texte (une option par ligne) en liste nettoyée."""
    return [line.strip() for line in text.splitlines() if line.strip()]
