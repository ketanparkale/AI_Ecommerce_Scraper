from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    scraper_service_url: str
    redis_url: str

    product_intelligence_api_url: str = "https://localhost:7087"
    product_intelligence_api_timeout_seconds: float = 180.0
    product_intelligence_api_ca_bundle: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


settings = Settings()