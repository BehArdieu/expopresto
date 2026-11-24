"""Chargement de la configuration depuis l'environnement."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "gpt-6.2-sol"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SCHOOL = {
    "country": "REPUBLIQUE DU BENIN",
    "ministry": (
        "MINISTERE DE L'ENSEIGNEMENT SECONDAIRE, "
        "TECHNIQUE ET DE LA FORMATION PROFESSIONNELLE"
    ),
    "school": "COLLEGE D'ENSEIGNEMENT GENERAL",
    "place": "DE PAHOU",
    "subject": "Philosophie",
}


@dataclass(frozen=True)
class Settings:
    """Paramètres nécessaires à l'appel du modèle."""

    openai_api_key: str
    openai_model: str


def env_file() -> Path:
    """Chemin du fichier .env placé à côté de app.py."""
    return PROJECT_ROOT / ".env"


def school_identity() -> dict[str, str]:
    """En-tête de la page de garde. Les variables d'environnement remplacent le modèle."""
    load_dotenv(env_file())
    names = {
        "country": "SCHOOL_COUNTRY",
        "ministry": "SCHOOL_MINISTRY",
        "school": "SCHOOL_NAME",
        "place": "SCHOOL_PLACE",
        "subject": "SCHOOL_SUBJECT",
    }
    identity = {}
    for key, variable in names.items():
        value = os.getenv(variable, "").strip()
        identity[key] = value or DEFAULT_SCHOOL[key]
    return identity


def load_settings() -> Settings:
    """Lit la clé API et le modèle. Une clé absente reste une chaîne vide.

    Une variable déjà présente dans le terminal garde la priorité sur le fichier.
    """
    load_dotenv(env_file())
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "").strip() or DEFAULT_MODEL
    return Settings(openai_api_key=api_key, openai_model=model)
