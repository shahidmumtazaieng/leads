"""Application configuration from environment."""
from pydantic_settings import BaseSettings
from pydantic import Field



class Settings(BaseSettings):
    """Settings loaded from environment variables."""

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/lead_automation",
        description="PostgreSQL connection URL (async driver)",
    )
    database_url_sync: str = Field(
        default="postgresql://postgres:postgres@localhost:5432/lead_automation",
        description="Sync URL for Alembic migrations",
    )

    # Kommo CRM
    kommo_subdomain: str = Field(default="", description="Kommo account subdomain (e.g. mycompany)")
    kommo_client_id: str = Field(default="", description="Kommo OAuth client ID")
    kommo_client_secret: str = Field(default="", description="Kommo OAuth client secret")
    kommo_redirect_uri: str = Field(
        default="http://localhost:8000/oauth/kommo/callback",
        description="OAuth redirect URI registered in Kommo",
    )
    kommo_refresh_token: str = Field(default="", description="Kommo OAuth refresh token (long-lived)")
    kommo_webhook_secret: str = Field(
        default="",
        description="Optional: secret to validate webhook requests",
    )

    # First WhatsApp message template (can be overridden via env)
    whatsapp_first_message: str = Field(
        default="Hello! Thank you for your interest. We have received your request and will get back to you shortly.",
        description="Default first message sent to new leads via WhatsApp",
    )

    # App
    debug: bool = Field(default=False, description="Enable debug logging")
    api_prefix: str = Field(default="/api", description="API route prefix")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
