from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    scraper_service_url: str
    redis_url: str

    product_intelligence_api_url: str = "http://localhost:5284"
    product_intelligence_api_timeout_seconds: float = 180.0
    product_intelligence_api_ca_bundle: str | None = None

    langsmith_tracing: bool = False
    langsmith_api_key: SecretStr | None = None
    langsmith_project: str = "shoppilot-dev"
    langsmith_endpoint: str = "https://aws.api.smith.langchain.com"
    langsmith_workspace_id: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )
    


settings = Settings()
