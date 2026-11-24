"""Tests du décodage de réponse, sans appel à l'API."""

import json

import pytest

import httpx2
from openai import APIStatusError, RateLimitError

from core.ai import (
    AIGenerationError,
    ExposeRequest,
    InvalidAIResponseError,
    MissingAPIKeyError,
    SYSTEM_PROMPT,
    describe_openai_status,
    build_user_prompt,
    estimate_speaking_minutes,
    generate_expose,
    parse_expose,
)
from core.outline import OutlinePart
from core.schemas import Expose
from core.config import Settings
from tests.test_schemas import valid_payload


def _request() -> ExposeRequest:
    return ExposeRequest(
        theme="L'eau",
        audience="Collège",
        duration_minutes=10,
        page_count=4,
        language="Français",
        extra_instructions="",
    )


def test_prompt_requires_a_clear_and_reliable_expose() -> None:
    prompt = build_user_prompt(_request())
    assert "Aucun plan imposé" in prompt
    assert "entre 3 et 6" in prompt
    assert "N'ajoute pas la clé illustration" in prompt
    assert '"illustration"' not in prompt
    assert "page de garde" not in prompt
    assert "questions_public" in prompt
    assert "notes_introduction" in prompt
    assert "vérifiées avant utilisation" in prompt
    for fragment in (
            "Progression logique",
        "terme technique",
        "Pas de remplissage",
        "faits établis",
        "statistique",
        "questions possibles du public",
    ):
        assert fragment in SYSTEM_PROMPT


def test_prompt_keeps_an_imposed_plan() -> None:
    request = ExposeRequest(
        theme="L'eau",
        audience="Collège",
        duration_minutes=10,
        page_count=4,
        language="Français",
        extra_instructions="",
        outline=(
            OutlinePart("Clarification conceptuelle", ("La démocratie",)),
            OutlinePart("Problématisation"),
        ),
    )
    prompt = build_user_prompt(request)
    assert "Plan imposé" in prompt
    assert "Clarification conceptuelle" in prompt
    assert "La démocratie" in prompt
    assert "Problématisation" in prompt


def test_prompt_asks_for_an_illustration_only_when_requested() -> None:
    request = _request()
    request = ExposeRequest(
        theme=request.theme,
        audience=request.audience,
        duration_minutes=request.duration_minutes,
        page_count=request.page_count,
        language=request.language,
        extra_instructions="",
        include_illustrations=True,
    )
    prompt = build_user_prompt(request)
    assert '"illustration"' in prompt
    assert "pas de personne réelle" in prompt


def test_prompt_asks_for_the_exact_french_keys() -> None:
    prompt = build_user_prompt(_request())

    for key in (
        "titre",
        "sous_titre",
        "introduction",
        "paragraphes",
        "puces",
        "notes",
        "notes_introduction",
        "notes_conclusion",
        "questions_public",
        "conclusion",
        "commentaire",
    ):
        assert f'"{key}"' in prompt
    assert "Le mot string ne doit apparaître dans aucune valeur." in prompt


def test_prompt_mentions_detail_level_and_recent_sources() -> None:
    request = ExposeRequest(
        theme="L'eau",
        audience="Lycée",
        duration_minutes=8,
        page_count=3,
        language="Français",
        extra_instructions="",
        detail_level="Détaillé",
        recent_sources=True,
        include_speaker_notes=True,
    )
    prompt = build_user_prompt(request)

    assert "Niveau de détail détaillé" in prompt
    assert "sources récentes et fiables" in prompt
    assert "notes_introduction" in prompt
    assert "moins de cinq ans" in prompt


def test_missing_speaker_notes_and_questions_are_explained() -> None:
    missing_notes = valid_payload()
    del missing_notes["notes_introduction"]
    with pytest.raises(InvalidAIResponseError, match="notes_introduction"):
        parse_expose(json.dumps(missing_notes))

    two_questions = valid_payload()
    two_questions["questions_public"] = two_questions["questions_public"][:2]
    with pytest.raises(InvalidAIResponseError, match="questions_public"):
        parse_expose(json.dumps(two_questions))


def test_speaking_time_is_estimated_from_the_written_text() -> None:
    expose = Expose.model_validate(valid_payload())
    minutes = estimate_speaking_minutes(expose, "Collège")
    assert minutes >= 1


def test_parse_expose_accepts_raw_json() -> None:
    expose = parse_expose(json.dumps(valid_payload()))
    assert expose.title == "L'eau dans la ville"


def test_parse_expose_strips_markdown_fence_and_rejects_invalid_json() -> None:
    fenced = "```json\n" + json.dumps(valid_payload()) + "\n```"
    assert parse_expose(fenced).sections[0].paragraphs

    with pytest.raises(InvalidAIResponseError, match="JSON valide"):
        parse_expose("Voici l'exposé : pas de JSON.")


def test_parse_expose_explains_a_schema_error() -> None:
    payload = valid_payload()
    del payload["sources"]

    with pytest.raises(InvalidAIResponseError, match="sources"):
        parse_expose(json.dumps(payload))


def _status_error(status_code: int, code: str, message: str) -> APIStatusError:
    request = httpx2.Request("POST", "https://api.openai.com/v1/chat/completions")
    response = httpx2.Response(status_code, request=request)
    body = {"message": message, "type": code, "code": code}
    error_type = RateLimitError if status_code == 429 else APIStatusError
    return error_type(f"Error code: {status_code} - {message}", response=response, body=body)


def test_exhausted_quota_names_billing_and_keeps_the_api_detail() -> None:
    error = _status_error(
        429,
        "insufficient_quota",
        "You exceeded your current quota, please check your plan and billing details.",
    )

    message = describe_openai_status(error, "gpt-6.2-sol")

    assert "crédit du compte est épuisé" in message
    assert "platform.openai.com/settings/organization/billing" in message
    assert "exceeded your current quota" in message


def test_temporary_rate_limit_asks_to_wait() -> None:
    error = _status_error(
        429,
        "rate_limit_exceeded",
        "Rate limit reached for gpt-6.2-sol. Please try again in 20s.",
    )

    message = describe_openai_status(error, "gpt-6.2-sol")

    assert "Attendez une minute" in message
    assert "crédit du compte est épuisé" not in message
    assert "try again in 20s" in message


def test_generate_expose_reports_quota_without_calling_the_network(monkeypatch) -> None:
    quota_error = _status_error(
        429,
        "insufficient_quota",
        "You exceeded your current quota, please check your plan and billing details.",
    )

    class Completions:
        def create(self, **kwargs: object) -> None:
            raise quota_error

    class Chat:
        completions = Completions()

    class Client:
        def __init__(self, **kwargs: object) -> None:
            self.chat = Chat()

    monkeypatch.setattr("core.ai.OpenAI", Client)
    monkeypatch.setattr(
        "core.ai.load_settings",
        lambda: Settings(openai_api_key="sk-test", openai_model="gpt-6.2-sol"),
    )

    with pytest.raises(AIGenerationError, match="crédit du compte est épuisé"):
        generate_expose(_request())


def test_generate_expose_requires_illustration_descriptions(monkeypatch) -> None:
    class Message:
        content = json.dumps(valid_payload())
        refusal = None

    class Choice:
        message = Message()
        finish_reason = "stop"

    class Completion:
        choices = [Choice()]

    class Completions:
        def create(self, **kwargs: object) -> Completion:
            return Completion()

    class Chat:
        completions = Completions()

    class Client:
        def __init__(self, **kwargs: object) -> None:
            self.chat = Chat()

    monkeypatch.setattr("core.ai.OpenAI", Client)
    monkeypatch.setattr(
        "core.ai.load_settings",
        lambda: Settings(openai_api_key="sk-test", openai_model="gpt-6.2-sol"),
    )
    request = ExposeRequest(
        theme="L'eau",
        audience="Collège",
        duration_minutes=10,
        page_count=4,
        language="Français",
        extra_instructions="",
        include_illustrations=True,
    )

    with pytest.raises(InvalidAIResponseError, match="illustration"):
        generate_expose(request)


def test_generate_expose_without_api_key_does_not_call_the_network(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.ai.load_settings",
        lambda: Settings(openai_api_key="", openai_model="gpt-6.2-sol"),
    )

    with pytest.raises(MissingAPIKeyError, match="OPENAI_API_KEY"):
        generate_expose(_request())
