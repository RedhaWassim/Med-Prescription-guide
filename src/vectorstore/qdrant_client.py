"""
Client Qdrant pour la gestion du vector store.
"""

from typing import Any

from loguru import logger
from qdrant_client import QdrantClient
from qdrant_client.http import models as qdrant_models

from src.config import settings


class QdrantVectorStore:
    """Client Qdrant pour le stockage vectoriel des documents RCP."""

    def __init__(self):
        self.client = QdrantClient(
            host=settings.qdrant_host,
            port=settings.qdrant_port,
        )
        self.collection_name = settings.qdrant_collection
        self.vector_size = settings.embeddings_dimension

    def verify_connectivity(self) -> bool:
        """Vérifie la connexion à Qdrant."""
        try:
            self.client.get_collections()
            logger.info("✅ Connexion Qdrant établie")
            return True
        except Exception as e:
            logger.error(f"❌ Erreur connexion Qdrant: {e}")
            return False

    def create_collection(self, recreate: bool = False) -> None:
        """Crée la collection pour les embeddings de médicaments."""
        collections = [c.name for c in self.client.get_collections().collections]

        if self.collection_name in collections:
            if recreate:
                logger.warning(f"⚠️  Suppression de la collection '{self.collection_name}'...")
                self.client.delete_collection(self.collection_name)
            else:
                logger.info(f"ℹ️  Collection '{self.collection_name}' existe déjà")
                return

        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=qdrant_models.VectorParams(
                size=self.vector_size,
                distance=qdrant_models.Distance.COSINE,
            ),
        )
        logger.info(f"✅ Collection '{self.collection_name}' créée (dim={self.vector_size})")

    def upsert_points(
        self,
        ids: list[str],
        vectors: list[list[float]],
        payloads: list[dict[str, Any]],
    ) -> None:
        """Insère ou met à jour des points dans la collection."""
        points = [
            qdrant_models.PointStruct(
                id=idx,
                vector=vector,
                payload=payload,
            )
            for idx, (vector, payload) in enumerate(zip(vectors, payloads), start=len(ids))
        ]

        # Utiliser les IDs fournis comme identifiants uniques
        points = [
            qdrant_models.PointStruct(
                id=hash(id_str) % (2**63),  # Convertir string en int64
                vector=vector,
                payload={**payload, "chunk_id": id_str},
            )
            for id_str, vector, payload in zip(ids, vectors, payloads)
        ]

        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
        )

    def search(
        self,
        query_vector: list[float],
        limit: int = 10,
        filters: dict[str, Any] | None = None,
    ) -> list[dict]:
        """Recherche les documents les plus similaires."""
        query_filter = None
        if filters:
            conditions = []
            for key, value in filters.items():
                if isinstance(value, list):
                    conditions.append(
                        qdrant_models.FieldCondition(
                            key=key,
                            match=qdrant_models.MatchAny(any=value),
                        )
                    )
                else:
                    conditions.append(
                        qdrant_models.FieldCondition(
                            key=key,
                            match=qdrant_models.MatchValue(value=value),
                        )
                    )
            query_filter = qdrant_models.Filter(must=conditions)

        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=limit,
            query_filter=query_filter,
        )

        return [
            {
                "score": hit.score,
                "payload": hit.payload,
            }
            for hit in results
        ]

    def get_collection_info(self) -> dict:
        """Retourne les informations sur la collection."""
        try:
            info = self.client.get_collection(self.collection_name)
            return {
                "name": self.collection_name,
                "points_count": info.points_count,
                "vectors_count": info.vectors_count,
                "status": info.status.value,
            }
        except Exception:
            return {"name": self.collection_name, "exists": False}

    def delete_collection(self) -> None:
        """Supprime la collection."""
        self.client.delete_collection(self.collection_name)
        logger.info(f"🗑️ Collection '{self.collection_name}' supprimée")


def get_qdrant_client() -> QdrantVectorStore:
    """Factory pour obtenir un client Qdrant."""
    return QdrantVectorStore()


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Qdrant Client CLI")
    parser.add_argument("--check", action="store_true", help="Check connectivity")
    parser.add_argument("--info", action="store_true", help="Show collection info")
    parser.add_argument("--create", action="store_true", help="Create collection")
    parser.add_argument("--recreate", action="store_true", help="Recreate collection")
    args = parser.parse_args()

    client = get_qdrant_client()

    if args.check:
        client.verify_connectivity()

    if args.create or args.recreate:
        client.create_collection(recreate=args.recreate)

    if args.info:
        info = client.get_collection_info()
        print("📊 Collection Info:")
        for key, value in info.items():
            print(f"   {key}: {value}")
