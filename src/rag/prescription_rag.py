"""
Pipeline RAG pour l'aide à la prescription médicamenteuse.
"""

from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from src.rag.llm_interface import get_llm, LLMInterface
from src.rag.retriever import get_retriever, HybridRetriever, RetrievalResult


@dataclass
class PatientCase:
    """Représentation d'un cas patient pour la prescription."""
    diagnosis: str
    current_medications: list[str] = field(default_factory=list)
    allergies: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    lab_results: dict[str, Any] = field(default_factory=dict)
    age: int | None = None
    weight_kg: float | None = None
    is_pregnant: bool = False
    is_breastfeeding: bool = False


@dataclass
class PrescriptionRecommendation:
    """Résultat de l'aide à la prescription."""
    patient_case: PatientCase
    recommended_medications: list[dict] = field(default_factory=list)
    justification: str = ""
    warnings: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    raw_llm_response: str = ""
    retrieval_result: RetrievalResult | None = None


class PrescriptionRAG:
    """
    Pipeline RAG complet pour l'aide à la prescription.

    Étapes:
    1. Analyse du cas patient
    2. Recherche hybride (vecteur + graphe)
    3. Construction du contexte
    4. Génération LLM
    5. Structuration de la réponse
    """

    SYSTEM_PROMPT = """Tu es un assistant d'aide à la prescription médicamenteuse.
Tu dois aider les professionnels de santé à identifier les médicaments appropriés
pour un patient donné, en tenant compte de ses contre-indications et traitements en cours.

IMPORTANT:
- Tu fournis une AIDE à la décision, pas un diagnostic
- Toujours mentionner les contre-indications et interactions potentielles
- Recommander de vérifier les informations avec les sources officielles (RCP)
- Ne jamais faire de prescription définitive

Format de réponse:
1. Analyse du cas
2. Médicaments recommandés (avec justification)
3. Points d'attention (CI, interactions)
4. Références aux documents consultés
"""

    def __init__(
        self,
        retriever: HybridRetriever | None = None,
        llm: LLMInterface | None = None,
        use_mock: bool = False,
    ):
        self.retriever = retriever or get_retriever(use_mock=use_mock)
        self.llm = llm or get_llm(use_mock=use_mock)

    def _prepare_conditions(self, case: PatientCase) -> list[str]:
        """Prépare la liste des conditions à vérifier."""
        conditions = list(case.conditions)

        if case.is_pregnant:
            conditions.append("grossesse")
        if case.is_breastfeeding:
            conditions.append("allaitement")
        if case.age and case.age > 75:
            conditions.append("personne âgée")
        if case.age and case.age < 18:
            conditions.append("enfant")

        # Vérifier la fonction rénale
        dfg = case.lab_results.get("dfg_ml_min")
        if dfg and dfg < 60:
            conditions.append("insuffisance rénale")
        if dfg and dfg < 30:
            conditions.append("insuffisance rénale sévère")

        # Ajouter les allergies
        conditions.extend(case.allergies)

        return list(set(conditions))

    def _build_patient_summary(self, case: PatientCase) -> str:
        """Construit un résumé textuel du patient."""
        parts = [f"**Diagnostic principal**: {case.diagnosis}"]

        if case.age:
            parts.append(f"**Âge**: {case.age} ans")
        if case.weight_kg:
            parts.append(f"**Poids**: {case.weight_kg} kg")

        if case.current_medications:
            meds = ", ".join(case.current_medications)
            parts.append(f"**Traitements en cours**: {meds}")

        if case.allergies:
            allergies = ", ".join(case.allergies)
            parts.append(f"**Allergies**: {allergies}")

        if case.conditions:
            conditions = ", ".join(case.conditions)
            parts.append(f"**Conditions particulières**: {conditions}")

        if case.is_pregnant:
            parts.append("**⚠️ Patiente enceinte**")
        if case.is_breastfeeding:
            parts.append("**⚠️ Patiente allaitante**")

        if case.lab_results:
            lab_parts = []
            for key, value in case.lab_results.items():
                lab_parts.append(f"{key}: {value}")
            parts.append(f"**Résultats labo**: {', '.join(lab_parts)}")

        return "\n".join(parts)

    def _build_prompt(self, case: PatientCase, retrieval: RetrievalResult) -> str:
        """Construit le prompt complet pour le LLM."""
        patient_summary = self._build_patient_summary(case)

        prompt = f"""{self.SYSTEM_PROMPT}

---

## Cas Patient

{patient_summary}

---

## Informations Médicamenteuses Disponibles

{retrieval.combined_context}

---

## Demande

Propose une aide à la prescription pour ce patient atteint de **{case.diagnosis}**.

Indique:
1. Les médicaments les plus appropriés parmi ceux identifiés
2. La justification de chaque choix
3. Les contre-indications à vérifier
4. Les interactions potentielles avec les traitements en cours
5. Les précautions particulières liées au profil du patient
"""
        return prompt

    def recommend(self, case: PatientCase) -> PrescriptionRecommendation:
        """
        Génère une recommandation de prescription pour un cas patient.

        Args:
            case: Le cas patient à analyser

        Returns:
            PrescriptionRecommendation avec les résultats
        """
        logger.info(f"🏥 Analyse du cas: {case.diagnosis}")

        # 1. Préparer les conditions
        conditions = self._prepare_conditions(case)
        logger.info(f"   Conditions identifiées: {conditions}")

        # 2. Recherche hybride
        retrieval = self.retriever.retrieve(
            query=case.diagnosis,
            patient_conditions=conditions,
            patient_medications=case.current_medications,
        )

        # 3. Construire le prompt
        prompt = self._build_prompt(case, retrieval)

        # 4. Générer la réponse LLM
        logger.info("🤖 Génération de la recommandation...")
        llm_response = self.llm.generate(prompt)

        # 5. Construire le résultat
        result = PrescriptionRecommendation(
            patient_case=case,
            justification=llm_response,
            raw_llm_response=llm_response,
            retrieval_result=retrieval,
        )

        # Extraire les références
        for res in retrieval.vector_results:
            payload = res.get("payload", {})
            ref = f"{payload.get('medication_title', 'N/A')} - {payload.get('section_title', '')}"
            result.references.append(ref)

        # Ajouter les médicaments du graphe
        for drug in retrieval.graph_results:
            result.recommended_medications.append({
                "name": drug.get("drug_name", "N/A"),
                "substances": drug.get("substances", []),
                "source": "graph_query",
            })

        # Ajouter les warnings basés sur les conditions
        if case.is_pregnant:
            result.warnings.append("Vérifier la compatibilité avec la grossesse pour tous les médicaments")
        if case.is_breastfeeding:
            result.warnings.append("Vérifier le passage dans le lait maternel")
        if "insuffisance rénale" in conditions:
            result.warnings.append("Adapter les posologies à la fonction rénale")

        logger.info(f"✅ Recommandation générée: {len(result.recommended_medications)} médicaments candidats")

        return result


def get_prescription_rag(use_mock: bool = False) -> PrescriptionRAG:
    """Factory pour obtenir le pipeline RAG."""
    return PrescriptionRAG(use_mock=use_mock)


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test prescription RAG")
    parser.add_argument("--diagnosis", type=str, default="hypertension artérielle", help="Diagnosis")
    parser.add_argument("--mock", action="store_true", help="Use mock services")
    args = parser.parse_args()

    # Créer un cas patient de test
    test_case = PatientCase(
        diagnosis=args.diagnosis,
        age=65,
        weight_kg=75,
        current_medications=["Metformine 1000mg"],
        allergies=["Pénicilline"],
        conditions=[],
        lab_results={"dfg_ml_min": 55},
    )

    rag = get_prescription_rag(use_mock=args.mock)
    result = rag.recommend(test_case)

    print("\n" + "=" * 60)
    print("RÉSULTAT DE L'AIDE À LA PRESCRIPTION")
    print("=" * 60)
    print(f"\n📋 Diagnostic: {result.patient_case.diagnosis}")
    print(f"\n💊 Médicaments candidats: {len(result.recommended_medications)}")
    for med in result.recommended_medications[:5]:
        print(f"   - {med['name']}")

    print(f"\n⚠️ Warnings: {len(result.warnings)}")
    for warning in result.warnings:
        print(f"   - {warning}")

    print(f"\n📚 Références: {len(result.references)}")
    for ref in result.references[:3]:
        print(f"   - {ref[:60]}...")

    print(f"\n💬 Justification LLM:\n{result.justification[:500]}...")
