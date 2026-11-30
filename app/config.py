# app/config.py

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
   
   DATABASE_URL: str

   SECRET_KEY: str

   ACCESS_TOKEN_EXPIRE_MINUTES: int = 15

   REFRESH_TOKEN_EXPIRE_DAYS: int = 7

   REFRESH_COOKIE_NAME: str = "refresh_token"

   COOKIE_SECURE: bool = True

   GOOGLE_GENAI_MODEL: str

   GOOGLE_GENAI_TEMPERATURE: float

   GOOGLE_GENAI_API_KEY: str

   LANGSMITH_API_KEY: str

   LANGSMITH_TRACING: bool

   LANGSMITH_PROJECT: str

   OTEL_SERVICE_NAME: str = "ai-task-manager"

   OTEL_EXPORTER_OTLP_ENDPOINT: str | None = None

   OTEL_EXPORTER_OTLP_PROTOCOL: str = "http/protobuf"

   OTEL_EXPORTER_OTLP_HEADERS: str | None = None

   REDIS_URL: str = "redis://localhost:6379/0"


   model_config = SettingsConfigDict(env_file=".env")

settings = Settings()