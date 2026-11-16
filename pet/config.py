"""Chargement centralisé de la configuration depuis .env."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, default))


def _float(name: str, default: float) -> float:
    return float(os.getenv(name, default))


@dataclass(frozen=True)
class Settings:
    # Asana
    asana_token: str = os.getenv("ASANA_TOKEN", "")
    asana_workspace_gid: str = os.getenv("ASANA_WORKSPACE_GID", "")
    asana_poll_seconds: int = _int("ASANA_POLL_SECONDS", 300)

    # Spotify
    spotify_client_id: str = os.getenv("SPOTIFY_CLIENT_ID", "")
    spotify_client_secret: str = os.getenv("SPOTIFY_CLIENT_SECRET", "")
    spotify_redirect_uri: str = os.getenv("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:8888/callback")
    spotify_poll_seconds: int = _int("SPOTIFY_POLL_SECONDS", 5)

    # Gmail
    gmail_credentials_path: Path = ROOT_DIR / os.getenv("GMAIL_CREDENTIALS_PATH", "credentials/credentials.json")
    gmail_token_path: Path = ROOT_DIR / os.getenv("GMAIL_TOKEN_PATH", "credentials/token.json")
    gmail_query: str = os.getenv("GMAIL_QUERY", "is:unread label:IMPORTANT")
    gmail_poll_seconds: int = _int("GMAIL_POLL_SECONDS", 120)

    # Claude
    claude_mode: str = os.getenv("CLAUDE_MODE", "cli")
    claude_cli_path: str = os.getenv("CLAUDE_CLI_PATH", "")
    claude_timeout_seconds: int = _int("CLAUDE_TIMEOUT_SECONDS", 120)

    # Personnalité du pet
    pet_name: str = os.getenv("PET_NAME", "Bonnie")
    persona_file: Path = ROOT_DIR / os.getenv("PET_PERSONA_FILE", "assets/persona/bonnie.md")
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")

    # Pet
    fps: int = _int("PET_FPS", 60)
    gravity: float = _float("PET_GRAVITY", 0.5)
    scale: int = _int("PET_SCALE", 3)
    walk_speed: float = _float("PET_WALK_SPEED", 1.5)
    bounce: float = _float("PET_BOUNCE", 0.55)
    max_throw_speed: float = _float("PET_MAX_THROW_SPEED", 45)
    platform_refresh_ms: int = _int("PET_PLATFORM_REFRESH_MS", 150)
    debug_platforms: bool = os.getenv("PET_DEBUG_PLATFORMS", "0") == "1"
    sleep_after_seconds: int = _int("PET_SLEEP_AFTER", 30)       # 0 = jamais
    sleep_mode: str = os.getenv("PET_SLEEP_MODE", "pc")          # "pc" ou "pet"

    # Assets
    sprites_dir: Path = ROOT_DIR / "assets" / "sprites"
    character: str = os.getenv("PET_CHARACTER", "character")


settings = Settings()