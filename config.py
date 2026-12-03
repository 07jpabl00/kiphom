"""Reads KIPHOM bot settings from environment variables (.env).

Secrets never live in code: everything comes from .env (see .env.example).
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv


class ConfigError(Exception):
    """Raised when a required setting is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    telegram_token: str
    user_hash_salt: str
    port: int
    log_level: str


_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
MIN_SALT_LENGTH = 16

# Read by vision/gemini_client.py and db/database.py; checked here so the bot
# fails at startup with a clear message instead of in the middle of a review.
REQUIRED_SERVICE_VARS = {
    "GEMINI_API_KEY": "la clave de Gemini (aistudio.google.com -> Get API key)",
    "SUPABASE_URL": "la URL del proyecto de Supabase",
    "SUPABASE_SERVICE_KEY": "la clave secreta de Supabase (sb_secret_...)",
}


def load_settings(env_file: str | None = ".env") -> Settings:
    """Load and validate settings.

    env_file=None skips reading the .env file (used by the tests).
    """
    if env_file:
        load_dotenv(env_file)

    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise ConfigError(
            "Falta TELEGRAM_BOT_TOKEN. Copia .env.example a .env "
            "y pega el token que te dio @BotFather."
        )

    raw_port = os.getenv("PORT", "8080").strip() or "8080"
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise ConfigError(f"PORT debe ser un número (recibido: '{raw_port}').") from exc
    if not 1 <= port <= 65535:
        raise ConfigError(f"PORT fuera de rango (recibido: {port}).")

    log_level = (os.getenv("LOG_LEVEL", "INFO").strip() or "INFO").upper()
    if log_level not in _LOG_LEVELS:
        raise ConfigError(f"LOG_LEVEL inválido: '{log_level}'.")

    # Without a salt, a hash of a Telegram id can be reversed by brute force.
    salt = os.getenv("USER_HASH_SALT", "").strip()
    if len(salt) < MIN_SALT_LENGTH:
        raise ConfigError(
            "USER_HASH_SALT falta o es muy corta (mínimo 16 caracteres). Genérala con: "
            'python -c "import secrets; print(secrets.token_hex(32))" y usa la misma en todo el equipo.'
        )

    missing = [f"{name} ({desc})" for name, desc in REQUIRED_SERVICE_VARS.items()
               if not os.getenv(name, "").strip()]
    if missing:
        raise ConfigError("Faltan en el .env: " + "; ".join(missing) + ".")

    return Settings(
        telegram_token=token,
        user_hash_salt=salt,
        port=port,
        log_level=log_level,
    )
