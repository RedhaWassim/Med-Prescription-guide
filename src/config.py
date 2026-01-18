"""
Configuration centralisée pour le projet Techia GraphRAG.
Utilise pydantic-settings pour la gestion des variables d'environnement.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration globale du projet."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ─────────────────────────────────────────────────────────────────────────
    # MinIO Configuration
    # ─────────────────────────────────────────────────────────────────────────
    minio_endpoint: str = "localhost:9000"
    minio_root_user: str = "minioadmin"
    minio_root_password: str = "minioadmin"
    minio_secure: bool = False

    # Bucket names
    bucket_bronze: str = "bronze"
    bucket_silver: str = "silver"
    bucket_gold: str = "gold"
    bucket_documents: str = "documents"

    # ─────────────────────────────────────────────────────────────────────────
    # Neo4j Configuration
    # ─────────────────────────────────────────────────────────────────────────
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password123"

    # ─────────────────────────────────────────────────────────────────────────
    # Qdrant Configuration
    # ─────────────────────────────────────────────────────────────────────────
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_grpc_port: int = 6334
    qdrant_collection: str = "medications_rcp"

    # ─────────────────────────────────────────────────────────────────────────
    # Embeddings Configuration
    # ─────────────────────────────────────────────────────────────────────────
    embeddings_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embeddings_dimension: int = 384
    hf_api_token: str | None = None

    # ─────────────────────────────────────────────────────────────────────────
    # LLM Configuration (Ollama)
    # ─────────────────────────────────────────────────────────────────────────
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "mistral"

    # ─────────────────────────────────────────────────────────────────────────
    # API Configuration
    # ─────────────────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_debug: bool = True

    # ─────────────────────────────────────────────────────────────────────────
    # Data Paths
    # ─────────────────────────────────────────────────────────────────────────
    data_dir: Path = Path("./data")
    raw_medicines_json: Path = Path("./data/scrapped/medicsearch.medicines.json")

    @property
    def sample_dir(self) -> Path:
        return self.data_dir / "sample"

    @property
    def bronze_dir(self) -> Path:
        return self.data_dir / "bronze"

    @property
    def silver_dir(self) -> Path:
        return self.data_dir / "silver"

    @property
    def gold_dir(self) -> Path:
        return self.data_dir / "gold"


@lru_cache
def get_settings() -> Settings:
    """Retourne l'instance singleton des settings."""
    return Settings()


# Export pour usage simple
settings = get_settings()
