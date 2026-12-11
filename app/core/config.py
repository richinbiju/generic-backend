from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_username: str = "neo4j"
    neo4j_password: str = "password"
    neo4j_database: str = "neo4j"
    api_prefix: str = "/api/v1"

    pg_host: str = "timescaledb"
    pg_port: int = 5432
    pg_user: str = "postgres"
    pg_password: str = "postgres"
    pg_db: str = "telemetry"

    kafka_bootstrap: str = "kafka:9092"
    kafka_topic: str = "telemetry"
    kafka_group_id: str = "telemetry-writer"

    ollama_base_url: str = "http://ollama:11434"
    ollama_model: str = "llama3.2"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()