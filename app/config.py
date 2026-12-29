from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")
    webhook_secret: SecretStr
    app_id: str
    private_key: SecretStr
    allowed_repos: list[str] = []
    database_url: str = "sqlite:///sentinel.db"
    redis_url: str = "redis://localhost:6379/0"
    api_token: SecretStr | None = None
    llm_api_key: SecretStr | None = None
    llm_model: str = "claude-sonnet-5-6"
