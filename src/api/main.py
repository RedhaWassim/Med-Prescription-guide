"""
Application FastAPI principale pour l'API d'aide à la prescription.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from src.api.schemas import HealthResponse
from src.api.routes.prescription import router as prescription_router
from src.config import settings


# ═══════════════════════════════════════════════════════════════════════════
# Lifespan (startup/shutdown)
# ═══════════════════════════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gestion du cycle de vie de l'application."""
    # Startup
    logger.info("🚀 Démarrage de l'API Techia GraphRAG")
    logger.info(f"   Mode debug: {settings.api_debug}")

    yield

    # Shutdown
    logger.info("👋 Arrêt de l'API")


# ═══════════════════════════════════════════════════════════════════════════
# Application FastAPI
# ═══════════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="Techia GraphRAG API",
    description="""
    ## API d'aide à la prescription médicamenteuse

    Cette API utilise une architecture **GraphRAG** combinant:
    - 🗃️ **MinIO** : Data Lake S3-compatible
    - 🦆 **DuckDB** : Transformations Medallion
    - 🕸️ **Neo4j** : Graphe de connaissances médicamenteuses
    - 🔍 **Qdrant** : Recherche vectorielle sémantique
    - 🤖 **Ollama/LLM** : Génération de recommandations

    ### ⚠️ Avertissement

    Ce système est une **aide à la décision** et ne remplace pas l'expertise
    d'un professionnel de santé. Les recommandations doivent toujours être
    validées par un médecin ou pharmacien.

    ---

    *Projet universitaire - Master IA / Data Engineering*
    """,
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ═══════════════════════════════════════════════════════════════════════════
# Middleware
# ═══════════════════════════════════════════════════════════════════════════

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En prod, restreindre aux origines autorisées
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ═══════════════════════════════════════════════════════════════════════════
# Routes
# ═══════════════════════════════════════════════════════════════════════════

app.include_router(prescription_router, prefix="/api/v1")


@app.get("/", tags=["Root"])
async def root():
    """Page d'accueil de l'API."""
    return {
        "name": "Techia GraphRAG API",
        "version": "0.1.0",
        "description": "API d'aide à la prescription médicamenteuse",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """Vérifie l'état de santé de l'API et des services."""
    services = {}

    # Vérifier MinIO
    try:
        from src.ingestion.minio_client import get_minio_client
        client = get_minio_client()
        client.client.list_buckets()
        services["minio"] = True
    except Exception:
        services["minio"] = False

    # Vérifier Qdrant
    try:
        from src.vectorstore.qdrant_client import get_qdrant_client
        client = get_qdrant_client()
        services["qdrant"] = client.verify_connectivity()
    except Exception:
        services["qdrant"] = False

    # Vérifier Neo4j
    try:
        from src.graph.neo4j_client import get_neo4j_client
        client = get_neo4j_client()
        services["neo4j"] = client.verify_connectivity()
        client.close()
    except Exception:
        services["neo4j"] = False

    # Vérifier Ollama
    try:
        from src.rag.llm_interface import OllamaLLM
        llm = OllamaLLM()
        services["ollama"] = llm.is_available()
    except Exception:
        services["ollama"] = False

    # Déterminer le status global
    all_ok = all(services.values())
    status = "healthy" if all_ok else "degraded"

    return HealthResponse(
        status=status,
        version="0.1.0",
        services=services,
    )


# ═══════════════════════════════════════════════════════════════════════════
# Entry point for uvicorn
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_debug,
    )
