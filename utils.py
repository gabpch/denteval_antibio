"""Helpers transverses : génération de code, validation, formatage de dates."""
from __future__ import annotations

import random
import re
from datetime import datetime, timezone

# Expression simple de validation d'adresse e-mail.
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Format d'affichage et de stockage des dates de réponse.
DATE_FMT = "%d/%m/%Y"


def generate_code() -> str:
    """Retourne un code aléatoire à exactement 6 chiffres (zéros initiaux possibles)."""
    return f"{random.randint(0, 999999):06d}"


def is_valid_email(email: str) -> bool:
    """Valide grossièrement le format d'une adresse e-mail."""
    return bool(_EMAIL_RE.match(email.strip())) if email else False


def is_valid_code(code: str) -> bool:
    """Le code doit faire exactement 6 chiffres."""
    return bool(code) and bool(re.fullmatch(r"\d{6}", code.strip()))


def utc_now_iso() -> str:
    """Horodatage courant en UTC, format ISO (stocké en base)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def format_timestamp(value: str | None) -> str:
    """Formate un horodatage ISO stocké en chaîne lisible (JJ/MM/AAAA HH:MM)."""
    if not value:
        return "—"
    try:
        dt = datetime.fromisoformat(value)
        return dt.strftime("%d/%m/%Y %H:%M")
    except (ValueError, TypeError):
        return value
