from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./immunomet.db"
    redis_url: str | None = None
    neo4j_uri: str | None = None
    neo4j_user: str = "neo4j"
    neo4j_password: str = "immunomet-graph"
    weaviate_url: str | None = None
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str = "gpt-4o-mini"
    dev_api_key: str = "imn_demo_dev"
    bootstrap_examples: bool = True
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001,http://localhost:3002,http://127.0.0.1:3002"
    imn_queue: str = "inline"

    def model_post_init(self, __context) -> None:
        for name in ("redis_url", "neo4j_uri", "weaviate_url", "llm_api_key", "llm_base_url"):
            value = getattr(self, name)
            if value == "":
                setattr(self, name, None)


def load_settings() -> Settings:
    return Settings()
