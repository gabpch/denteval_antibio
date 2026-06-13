# DentEval Antibio 🦷

Application web (Streamlit) d'**évaluation de la pertinence des prescriptions
d'antibiothérapie et d'antibioprophylaxie en odontologie**, pour la collecte de
données d'un audit de pratiques.

Deux types d'utilisateurs :

- **`user`** : remplit des questionnaires structurés en 5 étapes.
- **`admin`** : gère les comptes, le modèle du questionnaire, consulte/supprime
  les questionnaires, et dispose d'un dashboard (placeholder).

---

## Stack technique

- Python 3.11+
- [Streamlit](https://streamlit.io/) pour l'interface
- SQLite (bibliothèque standard `sqlite3`) — un seul fichier `denteval.db`
- `pandas` pour l'affichage des tableaux

---

## Installation

```bash
# 1. (recommandé) créer un environnement virtuel
python -m venv .venv
# Windows :
.venv\Scripts\activate
# macOS / Linux :
source .venv/bin/activate

# 2. installer les dépendances
pip install -r requirements.txt
```

## Lancement

```bash
streamlit run app.py
```

L'application s'ouvre dans le navigateur (par défaut `http://localhost:8501`).

Au **premier lancement** :

1. Le schéma de base est créé dans `denteval.db`.
2. Le modèle de questionnaire est amorcé depuis `questionnaire.json`
   (5 étapes et leurs questions).
3. Un **compte administrateur par défaut** est créé s'il n'existe aucun admin.

### Identifiants administrateur par défaut

| Champ   | Valeur                  |
|---------|-------------------------|
| E-mail  | `admin@denteval.local`  |
| Code    | `000000`                |

> ⚠️ Connectez-vous avec ce compte, créez les comptes réels, puis modifiez ou
> supprimez ce compte par défaut. Ces identifiants sont également rappelés à
> l'écran lors du tout premier lancement.

---

## Utilisation

### Côté utilisateur

- **Mes questionnaires** : liste avec dates de création/modification et statut
  (`En cours` / `Soumis`), indicateur de **quota** (`X / quota`).
- **Nouveau questionnaire** : désactivé si le quota est atteint.
- **Formulaire 5 étapes** : barre de progression, navigation
  Précédent / Suivant, sauvegarde automatique (upsert) à chaque « Suivant ».
- **Reprise** d'un questionnaire `ongoing` : pré-remplissage de toutes les
  réponses déjà saisies.
- **Soumission** disponible uniquement à la 5ᵉ étape ; les champs marqués `*`
  (obligatoires) bloquent la progression tant qu'ils ne sont pas renseignés.
- Un questionnaire **soumis** est consultable en lecture seule (non modifiable).

### Côté administrateur

L'admin a accès à l'espace utilisateur **plus** (via la barre latérale) :

1. **Modèle de questionnaire** : ajouter / modifier / supprimer étapes et
   questions (libellé, type `number`/`select`/`text`/`date`, options,
   obligatoire, position).
2. **Utilisateurs** : créer un compte avec **code à 6 chiffres pré-rempli
   aléatoirement** (régénérable et modifiable), définir rôle et quota ; éditer
   un compte existant, régénérer son code.
3. **Questionnaires** : lister/filtrer tous les questionnaires de tous les
   utilisateurs, consulter le détail, supprimer (avec confirmation).
4. **Dashboard** : placeholder (indicateurs à venir).

> **Impact d'une modification du modèle :** les réponses sont liées par
> `question_id`. Modifier le modèle affecte les **nouveaux** questionnaires ;
> une question supprimée ne s'affiche plus mais les données déjà saisies
> restent en base.

---

## Réinitialiser la base

Supprimez simplement le fichier de base ; il sera recréé et ré-amorcé au
prochain lancement :

```bash
# Windows
del denteval.db
# macOS / Linux
rm denteval.db
```

Un utilitaire `database.reset_db()` est également disponible.

---

## Déploiement & persistance

### Streamlit Community Cloud

L'app est déployable telle quelle, **mais attention** : sur Streamlit Community
Cloud le système de fichiers est **éphémère**. Le fichier `denteval.db` (et donc
toutes les données saisies) est **perdu à chaque redémarrage / redéploiement**.
C'est acceptable pour une démo, **pas** pour une collecte de données durable.

### Migration vers une base persistante

Pour un déploiement durable, remplacez SQLite par une base gérée (ex.
**PostgreSQL**) :

- Utilisez [`st.connection`](https://docs.streamlit.io/develop/api-reference/connections/st.connection)
  (`st.connection("postgres", type="sql")`) et stockez les identifiants dans
  `.streamlit/secrets.toml` (ou les *secrets* de Streamlit Cloud).
- Toute la logique SQL est centralisée dans `database.py` et `models.py` :
  adaptez la connexion et la syntaxe (`AUTOINCREMENT` → `SERIAL`,
  `ON CONFLICT … DO UPDATE` est compatible Postgres) sans toucher aux vues.

---

## Structure du projet

```
denteval_antibio/
├── app.py                       # Point d'entrée + routeur (rôle / état de session)
├── requirements.txt
├── questionnaire.json           # Données d'amorçage du questionnaire
├── database.py                  # Schéma, connexion, seed (template + admin)
├── auth.py                      # Authentification (e-mail + code 6 chiffres)
├── models.py                    # Accès données (CRUD)
├── views/
│   ├── login.py
│   ├── user_home.py
│   ├── questionnaire.py
│   ├── admin_template.py
│   ├── admin_users.py
│   ├── admin_questionnaires.py
│   └── admin_dashboard.py
├── utils.py                     # Helpers (code aléatoire, validation, dates)
└── README.md
```

---

## Notes de sécurité

L'authentification est volontairement **légère** (e-mail + code à 6 chiffres,
pas d'envoi d'e-mail). Le code est stocké **en clair** pour rester simple. En
production, il faudrait **hacher** le code (`hashlib`/`bcrypt`/`argon2`) et
comparer les empreintes — voir le `# TODO sécurité` dans `auth.py`.
