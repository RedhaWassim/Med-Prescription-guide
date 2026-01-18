"""
Schémas Pydantic pour l'API.
"""

from pydantic import BaseModel, Field
from typing import Any


# ═══════════════════════════════════════════════════════════════════════════
# Request Schemas
# ═══════════════════════════════════════════════════════════════════════════

class PatientCaseRequest(BaseModel):
    """Requête pour une aide à la prescription."""

    diagnosis: str = Field(..., description="Diagnostic principal du patient", min_length=1)
    current_medications: list[str] = Field(
        default=[],
        description="Liste des médicaments actuellement pris par le patient",
    )
    allergies: list[str] = Field(
        default=[],
        description="Allergies connues du patient",
    )
    conditions: list[str] = Field(
        default=[],
        description="Conditions particulières (ex: grossesse, insuffisance rénale)",
    )
    lab_results: dict[str, Any] = Field(
        default={},
        description="Résultats de laboratoire (ex: dfg_ml_min, creatinine)",
    )
    age: int | None = Field(
        default=None,
        description="Âge du patient",
        ge=0,
        le=150,
    )
    weight_kg: float | None = Field(
        default=None,
        description="Poids en kg",
        ge=0,
        le=500,
    )
    is_pregnant: bool = Field(
        default=False,
        description="Patiente enceinte",
    )
    is_breastfeeding: bool = Field(
        default=False,
        description="Patiente allaitante",
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "diagnosis": "hypertension artérielle",
                    "current_medications": ["Metformine 1000mg"],
                    "allergies": ["Pénicilline"],
                    "conditions": [],
                    "lab_results": {"dfg_ml_min": 55},
                    "age": 65,
                    "weight_kg": 75,
                    "is_pregnant": False,
                    "is_breastfeeding": False,
                }
            ]
        }
    }


class SearchRequest(BaseModel):
    """Requête pour une recherche simple."""

    query: str = Field(..., description="Requête de recherche", min_length=1)
    limit: int = Field(default=10, description="Nombre maximum de résultats", ge=1, le=100)
    filters: dict[str, Any] | None = Field(default=None, description="Filtres optionnels")


# ═══════════════════════════════════════════════════════════════════════════
# Response Schemas
# ═══════════════════════════════════════════════════════════════════════════

class MedicationCandidate(BaseModel):
    """Un médicament candidat pour la prescription."""

    name: str
    substances: list[str] = []
    source: str  # "graph_query" ou "vector_search"
    score: float | None = None


class PrescriptionResponse(BaseModel):
    """Réponse de l'aide à la prescription."""

    success: bool = True
    diagnosis: str
    recommended_medications: list[MedicationCandidate] = []
    justification: str
    warnings: list[str] = []
    references: list[str] = []
    patient_summary: dict[str, Any] = {}

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "success": True,
                    "diagnosis": "hypertension artérielle",
                    "recommended_medications": [
                        {
                            "name": "Ramipril 5mg",
                            "substances": ["Ramipril"],
                            "source": "graph_query",
                        }
                    ],
                    "justification": "Basé sur l'analyse du cas patient...",
                    "warnings": ["Adapter la posologie à la fonction rénale"],
                    "references": ["Ramipril - 4.1 Indications thérapeutiques"],
                    "patient_summary": {"age": 65, "conditions": ["insuffisance rénale"]},
                }
            ]
        }
    }


class SearchResult(BaseModel):
    """Un résultat de recherche."""

    score: float
    medication_id: str | None = None
    medication_title: str | None = None
    section_title: str | None = None
    content: str | None = None
    doc_type: str | None = None


class SearchResponse(BaseModel):
    """Réponse d'une recherche."""

    success: bool = True
    query: str
    results: list[SearchResult] = []
    count: int = 0


class HealthResponse(BaseModel):
    """Réponse du health check."""

    status: str
    version: str
    services: dict[str, bool]


class ErrorResponse(BaseModel):
    """Réponse d'erreur."""

    success: bool = False
    error: str
    detail: str | None = None
