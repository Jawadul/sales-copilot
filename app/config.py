from pydantic_settings import BaseSettings
from typing import Literal


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "extra": "ignore"}

    # Database
    DATABASE_URL: str = "postgresql+asyncpg://copilot:copilot@localhost:5434/sales_copilot"
    DATABASE_URL_SYNC: str = "postgresql://copilot:copilot@localhost:5434/sales_copilot"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # LLM
    LLM_PROVIDER: Literal["openai", "anthropic"] = "openai"
    OPENAI_API_KEY: str = ""
    ANTHROPIC_API_KEY: str = ""

    # HubSpot
    HUBSPOT_ACCESS_TOKEN: str = ""
    HUBSPOT_MOCK: bool = True
    HUBSPOT_WEBHOOK_SECRET: str = "secret"

    # Embeddings
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    EMBEDDING_DIM: int = 1536

    # App
    APP_ENV: Literal["development", "staging", "production"] = "development"
    LOG_LEVEL: str = "INFO"
    API_KEY: str = "dev-key-change-me"


settings = Settings()
