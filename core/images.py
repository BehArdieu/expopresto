"""Illustrations générées pour les parties d'un exposé."""

import base64
import os

from openai import APIStatusError, OpenAI, OpenAIError

from core.ai import AIGenerationError, ExportError, MissingAPIKeyError, describe_openai_status
from core.config import load_settings
from core.schemas import Expose

MAX_ILLUSTRATIONS = 4
DEFAULT_IMAGE_MODEL = "dall-e-3"


def generate_illustrations(
    expose: Expose,
    client: OpenAI | None = None,
) -> list[bytes | None]:
    """Crée au plus quatre images, dans l'ordre des parties."""
    settings = load_settings()
    if client is None and not settings.openai_api_key:
        raise MissingAPIKeyError(
            "Les illustrations n'ont pas été créées : la clé API OpenAI est absente. "
            "Le texte de l'exposé reste disponible."
        )
    if client is None:
        client = OpenAI(api_key=settings.openai_api_key, timeout=120.0, max_retries=0)
    model = os.getenv("OPENAI_IMAGE_MODEL", "").strip() or DEFAULT_IMAGE_MODEL
    images: list[bytes | None] = []
    for section in expose.sections[:MAX_ILLUSTRATIONS]:
        description = section.illustration.strip()
        if not description:
            images.append(None)
            continue
        images.append(_one_image(client, description, model))
    return images


def _one_image(client: OpenAI, description: str, model: str) -> bytes:
    prompt = (
        "Illustration pédagogique claire, sans texte, sans logo, sans personne réelle. "
        f"{description}"
    )
    try:
        response = client.images.generate(
            model=model,
            prompt=prompt[:1000],
            size="1024x1024",
            n=1,
            response_format="b64_json",
        )
    except APIStatusError as exc:
        raise AIGenerationError(
            "Une illustration n'a pas pu être créée. "
            "Le texte de l'exposé reste disponible si vous décochez l'option.\n\n"
            + describe_openai_status(exc, model)
        ) from exc
    except OpenAIError as exc:
        raise AIGenerationError(
            "Une illustration n'a pas pu être créée. "
            "Décochez l'option pour obtenir seulement le texte, ou réessayez."
        ) from exc
    data = getattr(response, "data", None) or []
    if not data:
        raise ExportError("L'API d'images a renvoyé une réponse vide.")
    encoded = getattr(data[0], "b64_json", None)
    if not encoded:
        raise ExportError(
            "L'illustration reçue n'est pas exploitable. "
            "Vérifiez OPENAI_IMAGE_MODEL, ou décochez l'option."
        )
    try:
        return base64.b64decode(encoded)
    except (ValueError, TypeError) as exc:
        raise ExportError("L'illustration reçue n'a pas pu être lue.") from exc
