"""Chargement du fichier .env du projet."""

from pathlib import Path

from core.config import env_file, load_settings


def test_env_file_sits_next_to_the_app() -> None:
    assert env_file() == Path(__file__).resolve().parents[1] / ".env"


def test_settings_come_from_the_project_env_file(monkeypatch, tmp_path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text(
        "OPENAI_API_KEY=test-key\nOPENAI_MODEL=modele-test\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("core.config.env_file", lambda: env_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    settings = load_settings()

    assert settings.openai_api_key == "test-key"
    assert settings.openai_model == "modele-test"


def test_blank_model_uses_the_default(monkeypatch, tmp_path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("OPENAI_API_KEY=test-key\nOPENAI_MODEL=\n", encoding="utf-8")
    monkeypatch.setattr("core.config.env_file", lambda: env_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    settings = load_settings()

    assert settings.openai_model == "gpt-6.2-sol"


def test_existing_environment_variable_wins_over_the_file(monkeypatch, tmp_path) -> None:
    env_path = tmp_path / ".env"
    env_path.write_text("OPENAI_API_KEY=test-key\n", encoding="utf-8")
    monkeypatch.setattr("core.config.env_file", lambda: env_path)
    monkeypatch.setenv("OPENAI_API_KEY", "cle-du-terminal")

    settings = load_settings()

    assert settings.openai_api_key == "cle-du-terminal"
