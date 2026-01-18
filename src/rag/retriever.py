"""
Retriever combinant recherche vectorielle (Qdrant) et graphe (Neo4j).
"""

from dataclasses import dataclass, field
from typing import Any

from loguru import logger

from src.vectorstore.embeddings import get_embeddings_provider, EmbeddingProvider
from src.vectorstore.qdrant_client import get_qdrant_client, QdrantVectorStore
from src.graph.neo4j_client import get_neo4j_client, Neo4jClient


@dataclass
class RetrievalResult:
    """Résultat d'une recherche combinée."""
    query: str
    vector_results: list[dict] = field(default_factory=list)
    graph_results: list[dict] = field(default_factory=list)
    combined_context: str = ""


class HybridRetriever:
    """
    Retriever hybride combinant:
    - Recherche vectorielle (Qdrant) pour la similarité sémantique
    - Recherche dans le graphe (Neo4j) pour les relations structurées
    """

    def __init__(
        self,
        qdrant: QdrantVectorStore | None = None,
        neo4j: Neo4jClient | None = None,
        embeddings: EmbeddingProvider | None = None,
        use_mock_embeddings: bool = False,
    ):
        self.qdrant = qdrant or get_qdrant_client()
        self.neo4j = neo4j or get_neo4j_client()
        self.embeddings = embeddings or get_embeddings_provider(use_mock=use_mock_embeddings)

    def search_vector(
        self,
        query: str,
        limit: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict]:
        """Recherche vectorielle dans Qdrant."""
        try:
            query_vector = self.embeddings.embed_text(query)
            results = self.qdrant.search(
                query_vector=query_vector,
                limit=limit,
                filters=filters,
            )
            return results
        except Exception as e:
            logger.error(f"Erreur recherche vectorielle: {e}")
            return []

    def search_graph_for_condition(
        self,
        conditions: list[str],
        current_medications: list[str] | None = None,
    ) -> list[dict]:
        """
        Recherche dans le graphe les médicaments appropriés.

        Args:
            conditions: Liste de conditions du patient (ex: ["grossesse", "insuffisance rénale"])
            current_medications: Médicaments actuels (pour vérifier les interactions)

        Returns:
            Liste de médicaments potentiels
        """
        try:
            # Chercher les médicaments NON contre-indiqués pour ces conditions
            query = """
            // Trouver les médicaments qui ne sont PAS contre-indiqués pour ces conditions
            MATCH (d:Drug)
            WHERE NOT EXISTS {
                MATCH (d)-[:CONTRAINDICATED_FOR]->(c:Condition)
                WHERE c.name IN $conditions
            }
            RETURN d.drug_id AS drug_id,
                   d.name AS drug_name,
                   d.substances AS substances,
                   d.forme AS forme
            LIMIT 20
            """

            results = self.neo4j.run_query(query, {"conditions": conditions})
            return results

        except Exception as e:
            logger.error(f"Erreur recherche graphe: {e}")
            return []

    def search_graph_for_indication(self, indication: str) -> list[dict]:
        """Recherche les médicaments traitant une indication."""
        try:
            query = """
            MATCH (d:Drug)-[:TREATS]->(dis:Disease)
            WHERE toLower(dis.name) CONTAINS toLower($indication)
               OR toLower(dis.full_text) CONTAINS toLower($indication)
            RETURN d.drug_id AS drug_id,
                   d.name AS drug_name,
                   d.substances AS substances,
                   dis.name AS indication
            LIMIT 10
            """
            results = self.neo4j.run_query(query, {"indication": indication})
            return results

        except Exception as e:
            logger.error(f"Erreur recherche indication: {e}")
            return []

    def retrieve(
        self,
        query: str,
        patient_conditions: list[str] | None = None,
        patient_medications: list[str] | None = None,
        vector_limit: int = 5,
        graph_limit: int = 10,
    ) -> RetrievalResult:
        """
        Recherche hybride combinant vecteurs et graphe.

        Args:
            query: Requête de recherche (diagnostic, symptôme, etc.)
            patient_conditions: Conditions du patient à exclure
            patient_medications: Médicaments actuels
            vector_limit: Nombre de résultats vectoriels
            graph_limit: Nombre de résultats graphe

        Returns:
            RetrievalResult avec les résultats combinés
        """
        result = RetrievalResult(query=query)

        # 1. Recherche vectorielle
        logger.info(f"🔍 Recherche vectorielle: '{query[:50]}...'")
        result.vector_results = self.search_vector(query, limit=vector_limit)
        logger.info(f"   → {len(result.vector_results)} résultats")

        # 2. Recherche dans le graphe
        if patient_conditions:
            logger.info(f"🕸️ Recherche graphe avec conditions: {patient_conditions}")
            result.graph_results = self.search_graph_for_condition(
                conditions=patient_conditions,
                current_medications=patient_medications,
            )
        else:
            logger.info(f"🕸️ Recherche graphe par indication: '{query[:30]}...'")
            result.graph_results = self.search_graph_for_indication(query)

        logger.info(f"   → {len(result.graph_results)} résultats")

        # 3. Combiner en contexte textuel
        result.combined_context = self._build_context(result)

        return result

    def _build_context(self, result: RetrievalResult) -> str:
        """Construit le contexte textuel à partir des résultats."""
        parts = []

        # Contexte vectoriel (documents RCP)
        if result.vector_results:
            parts.append("## Documents RCP pertinents\n")
            for i, res in enumerate(result.vector_results, 1):
                payload = res.get("payload", {})
                parts.append(f"### Document {i}: {payload.get('medication_title', 'N/A')}")
                parts.append(f"Section: {payload.get('section_title', 'N/A')}")
                parts.append(f"Contenu: {payload.get('content', 'N/A')[:500]}...")
                parts.append("")

        # Contexte graphe (médicaments candidats)
        if result.graph_results:
            parts.append("\n## Médicaments candidats (graphe)\n")
            for drug in result.graph_results:
                name = drug.get("drug_name", "N/A")
                substances = drug.get("substances", [])
                subs_str = ", ".join(substances) if substances else "N/A"
                parts.append(f"- **{name}** (DCI: {subs_str})")

        return "\n".join(parts)


def get_retriever(use_mock: bool = False) -> HybridRetriever:
    """Factory pour obtenir un retriever."""
    return HybridRetriever(use_mock_embeddings=use_mock)


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test retriever")
    parser.add_argument("--query", type=str, default="hypertension artérielle", help="Search query")
    parser.add_argument("--mock", action="store_true", help="Use mock embeddings")
    args = parser.parse_args()

    retriever = get_retriever(use_mock=args.mock)

    result = retriever.retrieve(
        query=args.query,
        patient_conditions=["grossesse"],
    )

    print(f"\n📝 Query: {result.query}")
    print(f"📄 Vector results: {len(result.vector_results)}")
    print(f"🕸️ Graph results: {len(result.graph_results)}")
    print(f"\n📋 Combined context:\n{result.combined_context[:1000]}...")
