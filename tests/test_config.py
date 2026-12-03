import pytest

import config

ENV_VARS = ["TELEGRAM_BOT_TOKEN", "USER_HASH_SALT", "PORT", "LOG_LEVEL",
            "GEMINI_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for name in ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "fake-token")
    monkeypatch.setenv("USER_HASH_SALT", "x" * 32)
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini")
    monkeypatch.setenv("SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "sb_secret_fake")


def test_missing_token_fails_with_clear_message(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN")
    with pytest.raises(config.ConfigError, match="TELEGRAM_BOT_TOKEN"):
        config.load_settings(env_file=None)


def test_defaults():
    settings = config.load_settings(env_file=None)
    assert settings.port == 8080
    assert settings.log_level == "INFO"


@pytest.mark.parametrize("var,value", [("PORT", "abc"), ("PORT", "70000"), ("LOG_LEVEL", "LOUD")])
def test_invalid_values_fail(monkeypatch, var, value):
    monkeypatch.setenv(var, value)
    with pytest.raises(config.ConfigError):
        config.load_settings(env_file=None)


@pytest.mark.parametrize("salt", ["", "short"])
def test_missing_or_short_salt_fails(monkeypatch, salt):
    monkeypatch.setenv("USER_HASH_SALT", salt)
    with pytest.raises(config.ConfigError, match="USER_HASH_SALT"):
        config.load_settings(env_file=None)


@pytest.mark.parametrize("var", ["GEMINI_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY"])
def test_missing_service_key_fails_at_startup(monkeypatch, var):
    monkeypatch.delenv(var)
    with pytest.raises(config.ConfigError, match=var):
        config.load_settings(env_file=None)
