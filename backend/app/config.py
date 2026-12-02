from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "AI Career Automation Platform"
    # SQLite by default for zero-setup dev. Use PostgreSQL in production, e.g.
    # postgresql+psycopg2://user:pass@localhost:5432/careerai
    database_url: str = "sqlite:///./career.db"
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 60 * 12
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # LLM (kept server-side only)
    anthropic_api_key: str = ""
    llm_model: str = "claude-sonnet-5-5"
    llm_max_tokens: int = 4000

    # Optional: raises GitHub API rate limit from 60 to 5000 req/hour
    github_token: str = ""

    max_upload_mb: int = 5

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_configured(self) -> bool:
        return bool(self.anthropic_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
