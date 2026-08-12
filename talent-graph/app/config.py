"""
Application settings, read from environment variables (and a local .env file
during development). Connection credentials are never hard-coded or committed.
"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    neo4j_uri: str = "bolt+s://localhost:7687"
    neo4j_user: str = "cognodb"
    neo4j_password: str = ""
    neo4j_database: str | None = None

    app_name: str = "TalentGraph"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
