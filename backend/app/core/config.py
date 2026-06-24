"""
Theoker Application Configuration
Reads settings from environment variables.
"""
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://theoker:theoker@postgres:5432/theoker"

    # JWT
    JWT_SECRET: str = "dev-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_MINUTES: int = 1440  # 24 hours

    # Ollama — used ONLY for embeddings (kept local; vectors never leave the machine).
    OLLAMA_HOST: str = "http://ollama:11434"
    OLLAMA_EMBED_MODEL: str = "nomic-embed-text"

    # Chat / reasoning via a hosted OpenAI-compatible gateway (OpenRouter by default).
    # Free models are available on OpenRouter — pick a current one at
    # https://openrouter.ai/models?max_price=0 and set LLM_CHAT_MODEL.
    LLM_BASE_URL: str = "https://openrouter.ai/api/v1"
    LLM_API_KEY: str = ""
    LLM_CHAT_MODEL: str = "meta-llama/llama-3.3-70b-instruct:free"
    # Optional OpenRouter attribution headers (harmless for other gateways).
    LLM_APP_TITLE: str = "Theoker"
    LLM_APP_REFERER: str = "http://localhost:3000"

    # File Storage
    UPLOAD_DIR: str = "/app/uploads"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
