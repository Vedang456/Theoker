"""
Theoker Application Configuration
Reads settings from environment variables.
"""
import json
from pathlib import Path

from pydantic_settings import BaseSettings

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _folders(value: str) -> list[Path]:
    return [Path(f.strip()).expanduser() for f in value.split(",") if f.strip()]


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://theoker:theoker@localhost:5433/theoker"

    # Auth. False disables login and register: every request acts as one local user.
    # Only safe while the API is reachable from this machine alone.
    AUTH_ENABLED: bool = True

    # JWT
    JWT_SECRET: str = "dev-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = 1440  # 24 hours

    # OpenAI — embeddings, chat and enrichment.
    OPENAI_API_KEY: str = ""
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"
    # Changing the model means a new migration (vector size) and a re-embed.
    OPENAI_EMBED_MODEL: str = "text-embedding-3-small"  # 1536 dimensions

    # Chat / reasoning. Any OpenAI-compatible gateway works; leave LLM_API_KEY empty
    # to use OPENAI_API_KEY with the default OpenAI URL.
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_API_KEY: str = ""
    LLM_CHAT_MODEL: str = "gpt-6-luna"
    # Most text from your files given to the model for one question (estimated tokens).
    CONTEXT_TOKEN_LIMIT: int = 8000

    # File Storage
    UPLOAD_DIR: str = str(BACKEND_DIR / "uploads")

    # Watchdog: folders to catalog, comma separated. The home folder unless narrowed; the
    # never-read rules decide what is left out. Empty means none.
    WATCH_FOLDERS: str = "~"
    # Folders whose content is never sent to OpenAI.
    NEVER_SEND_FOLDERS: str = ""
    SPACE_LIMIT_MB: int = 1024
    # Remembers files the indexer refused, so they are not reported as new each time.
    # Where the dots of the vector map were last placed.
    MAP_CACHE_FILE: str = str(BACKEND_DIR / "vector_map_cache.npz")
    INDEX_STATE_FILE: str = str(BACKEND_DIR / "index_state.json")
    # Folders chosen on the Files screen. When present it replaces the two settings above.
    FOLDERS_FILE: str = str(BACKEND_DIR / "watch_folders.json")

    class Config:
        # The one .env at the repository root. Real environment variables take priority.
        env_file = BACKEND_DIR.parent / ".env"
        case_sensitive = True
        extra = "ignore"  # .env also holds POSTGRES_* for the database container

    @property
    def watch_folders(self) -> list[Path]:
        return _folders(self._chosen("watch", self.WATCH_FOLDERS))

    @property
    def never_send_folders(self) -> list[Path]:
        return _folders(self._chosen("never_send", self.NEVER_SEND_FOLDERS))

    def _chosen(self, key: str, fallback: str) -> str:
        try:
            return ",".join(json.loads(Path(self.FOLDERS_FILE).read_text())[key])
        except FileNotFoundError:
            return fallback

    def save_folders(self, watch: list[str], never_send: list[str]) -> None:
        Path(self.FOLDERS_FILE).write_text(json.dumps({"watch": watch, "never_send": never_send}, indent=2))

    @property
    def llm_api_key(self) -> str:
        if self.LLM_API_KEY:
            return self.LLM_API_KEY
        # Never send the OpenAI key to a different gateway.
        return self.OPENAI_API_KEY if self.LLM_BASE_URL == self.OPENAI_BASE_URL else ""


settings = Settings()
