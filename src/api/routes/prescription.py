"""
Routes pour l'aide à la prescription.
"""

from fastapi import APIRouter, HTTPException
from loguru import logger

from src.api.schemas import (
    PatientCaseRequest,
    PrescriptionResponse,
    MedicationCandidate,
    SearchRequest,
    SearchResponse,
    SearchResult,
    ErrorResponse,
)
from src.rag.prescription_rag import PatientCase, get_prescription_rag
from src.vectorstore.qdrant_client import get_qdrant_client
from src.vectorstore.embeddings import get_embeddings_provider

router = APIRouter(prefix="/prescription", tags=["Prescription"])


@router.post(
    "",
    response_model=PrescriptionResponse,
    responses={
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
    summary="Aide à la prescription",
    description="""
    Génère une aide à la prescription médicamenteuse pour un cas patient donné.
    
    Le système analyse:
    - Le diagnostic principal
    - Les contre-indications du patient (grossesse, IR, allergies, etc.)
    - Les traitements en cours (interactions)
    
    Et retourne:
    - Une liste de médicaments candidats
    - Une justification générée par LLM
    - Des warnings spécifiques au patient
    - Les références documentaires utilisées
    """,
)
async def prescribe(request: PatientCaseRequest) -> PrescriptionResponse:
    """Endpoint principal d'aide à la prescription."""
    try:
        logger.info(f"📥 Requête prescription: {request.diagnosis}")

        # Convertir la requête en PatientCase
        case = PatientCase(
            diagnosis=request.diagnosis,
            current_medications=request.current_medications,
            allergies=request.allergies,
            conditions=request.conditions,
            lab_results=request.lab_results,
            age=request.age,
            weight_kg=request.weight_kg,
            is_pregnant=request.is_pregnant,
            is_breastfeeding=request.is_breastfeeding,
        )

        # Obtenir la recommandation
        # Note: use_mock=True pour les tests sans Ollama/services
        rag = get_prescription_rag(use_mock=True)  # TODO: configurer via env
        result = rag.recommend(case)

        # Construire la réponse
        medications = [
            MedicationCandidate(
                name=med["name"],
                substances=med.get("substances", []),
                source=med.get("source", "unknown"),
            )
            for med in result.recommended_medications
        ]

        return PrescriptionResponse(
            success=True,
            diagnosis=request.diagnosis,
            recommended_medications=medications,
            justification=result.justification,
            warnings=result.warnings,
            references=result.references,
            patient_summary={
                "age": request.age,
                "conditions": request.conditions,
                "allergies": request.allergies,
                "is_pregnant": request.is_pregnant,
            },
        )

    except Exception as e:
        logger.error(f"❌ Erreur prescription: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/search",
    response_model=SearchResponse,
    summary="Recherche dans les documents",
    description="Recherche vectorielle dans les RCP et documents médicamenteux.",
)
async def search(request: SearchRequest) -> SearchResponse:
    """Recherche sémantique dans les documents."""
    try:
        logger.info(f"🔍 Recherche: {request.query}")

        # Initialiser les clients
        qdrant = get_qdrant_client()
        embeddings = get_embeddings_provider(use_mock=True)  # TODO: configurer

        # Générer l'embedding de la requête
        query_vector = embeddings.embed_text(request.query)

        # Rechercher
        results = qdrant.search(
            query_vector=query_vector,
            limit=request.limit,
            filters=request.filters,
        )

        # Formater les résultats
        search_results = [
            SearchResult(
                score=res["score"],
                medication_id=res["payload"].get("medication_id"),
                medication_title=res["payload"].get("medication_title"),
                section_title=res["payload"].get("section_title"),
                content=res["payload"].get("content", "")[:500],
                doc_type=res["payload"].get("doc_type"),
            )
            for res in results
        ]

        return SearchResponse(
            success=True,
            query=request.query,
            results=search_results,
            count=len(search_results),
        )

    except Exception as e:
        logger.error(f"❌ Erreur recherche: {e}")
        raise HTTPException(status_code=500, detail=str(e))
