from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    database_url: str = "sqlite:///./iot_vehicle.db"
    admin_api_key: str = "change-this-admin-key"
    aes_secret_key: str = "IqbalSkripsi128!"
    hmac_secret_key: str = "IqbalHmacSecret256!"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    ai_timeout_seconds: float = 8.0
    ai_max_retries: int = 3
    rate_limit_max_requests: int = 120
    rate_limit_window_seconds: int = 60

    model_config = SettingsConfigDict(
        env_file=(".env", "backend/.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
