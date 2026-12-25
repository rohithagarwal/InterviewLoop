from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_DB_PATH = ROOT_DIR / "database" / "interviewloop.db"


class Settings(BaseSettings):
    app_name: str = "InterviewLoop"
    app_env: str = "development"
    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    llm_provider: str = "local"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Optional Meeting Intelligence Providers
    recall_api_key: str = ""
    recall_region: str = "us-west-2"
    recall_webhook_secret: str = ""
    deepgram_api_key: str = ""
    # Optional Storage Backend (local | r2)
    storage_backend: str = "local"
    recordings_dir: str = str(ROOT_DIR / "database" / "recordings")
    r2_endpoint_url: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket_name: str = ""

    # Optional Email Provider (resend | smtp)
    email_provider: str = "resend"
    resend_api_key: str = ""
    resend_from: str = ""
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
