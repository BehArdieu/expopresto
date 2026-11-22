"""Chargement de la configuration depuis l'environnement."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

DEFAULT_MODEL = "gpt-6.2-sol"


@dataclass(frozen=True)
class Settings:
    """Paramètres nécessaires à l'appel du modèle."""

    openai_api_key: str
    openai_model: str


def load_settings() -> Settings:
    """Lit la clé API et le modèle. Une clé absente reste une chaîne vide."""
    load_dotenv()
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    model = os.getenv("OPENAI_MODEL", "").strip() or DEFAULT_MODEL
    return Settings(openai_api_key=api_key, openai_model=model)
