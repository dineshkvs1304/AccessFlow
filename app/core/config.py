from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "AccessFlow"
    app_version: str = "0.1.0"
    app_env: str = "development"
    debug: bool = False

    database_url: str = "postgresql+psycopg://username:password@localhost:5432/accessflow"

    jwt_secret: SecretStr = SecretStr("")
    jwt_algorithm: str = "HS256"
    jwt_issuer: str = "accessflow"
    jwt_audience: str = "accessflow-api"

    access_token_expire_minutes: int = Field(
        default=30,
        ge=1,
        le=120,
    )

    enterprise_base_url: str = "http://127.0.0.1:8000/api/v1/enterprise"

    enterprise_client_id: str = "accessflow-mcp"
    enterprise_client_secret: SecretStr = SecretStr("")

    enterprise_token_expire_minutes: int = Field(
        default=15,
        ge=1,
        le=60,
    )

    tool_timeout_seconds: float = Field(
        default=5.0,
        gt=0,
    )

    tool_max_attempts: int = Field(
        default=3,
        ge=1,
        le=5,
    )

    tool_retry_base_seconds: float = Field(
        default=0.25,
        ge=0,
    )

    rag_policy_directory: str = "data/policies"
    rag_vector_directory: str = "storage/chroma"

    rag_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"

    rag_embedding_device: str = "cpu"

    rag_chunk_size: int = Field(default=500, ge=100)
    rag_chunk_overlap: int = Field(default=80, ge=0)
    rag_chunk_strategy: str = "section"
    rag_top_k: int = Field(default=5, ge=1, le=20)
    ontology_directory: str = "data/ontology"
    agent_llm_provider: str = "groq"

    agent_llm_model: str = "openai/gpt-oss-120b"

    groq_api_key: SecretStr = SecretStr("")

    agent_llm_timeout_seconds: float = Field(
        default=30.0,
        gt=0,
    )

    agent_llm_max_retries: int = Field(
        default=2,
        ge=0,
        le=5,
    )

    agent_retrieval_top_k: int = Field(
        default=5,
        ge=1,
        le=20,
    )

    agent_rag_directory: str = "storage/chroma"

    agent_rag_collection: str = ""

    agent_embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    workflow_approval_timeout_hours: int = Field(
        default=72,
        ge=1,
        le=168,
    )

    workflow_max_revalidation_age_seconds: int = Field(
        default=300,
        ge=1,
        le=3600,
    )

    workflow_provisioning_mode: str = "simulation"

    workflow_checkpoint_pool_min_size: int = Field(
        default=1,
        ge=1,
        le=10,
    )

    workflow_checkpoint_pool_max_size: int = Field(
        default=5,
        ge=1,
        le=20,
    )
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
