from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "dev"
    app_base_url: str = "http://localhost:8000"

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/qbo_accrual"
    redis_url: str = "redis://localhost:6379/0"

    intuit_client_id: str = ""
    intuit_client_secret: str = ""
    intuit_redirect_uri: str = "http://localhost:8000/auth/callback"
    intuit_scope: str = "com.intuit.quickbooks.accounting"
    intuit_environment: str = "sandbox"
    intuit_webhook_verifier_token: str = ""

    encryption_key: str = ""


settings = Settings()
