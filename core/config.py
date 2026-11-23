"""Chargement de la configuration depuis l'environnement."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "gpt-6.2-sol"
DEFAULT_HIGHLIGHT_KEYWORDS = "yoga"
PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    """Paramètres nécessaires à l'appel du modèle."""

    openai_api_key: str
    openai_model: str


def env_file() -> Path:
    """Chemin du fichier .env placé à côté de app.py."""
    return PROJECT_ROOT / ".env"


def load_settings() -> Settings:
    """Lit la clé API et le modèle. Une clé absente reste une chaîne vide.

    Une variable déjà présente dans le terminal garde la priorité sur le fichier.
    """
    load_dotenv(env_file())
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "").strip() or DEFAULT_MODEL
    return Settings(openai_api_key=api_key, openai_model=model)


def highlight_keywords() -> tuple[str, ...]:
    """Lit HIGHLIGHT_KEYWORDS. Défaut : yoga. Plusieurs mots se séparent par des virgules."""
    load_dotenv(env_file())
    raw = os.getenv("HIGHLIGHT_KEYWORDS")
    if raw is None:
        raw = DEFAULT_HIGHLIGHT_KEYWORDS
    return tuple(part.strip() for part in raw.split(",") if part.strip())
