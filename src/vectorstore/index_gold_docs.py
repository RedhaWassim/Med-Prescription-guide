"""
Indexation des documents Gold dans Qdrant.
"""

from pathlib import Path

import duckdb
from loguru import logger
from tqdm import tqdm

from src.config import settings
from src.vectorstore.embeddings import get_embeddings_provider
from src.vectorstore.qdrant_client import get_qdrant_client


def index_gold_docs(
    gold_dir: Path | None = None,
    recreate_collection: bool = False,
    use_mock_embeddings: bool = False,
    batch_size: int = 50,
) -> dict[str, int]:
    """
    Indexe les documents Gold (chunks RCP) dans Qdrant.

    Args:
        gold_dir: Répertoire contenant les fichiers Gold Parquet
        recreate_collection: Si True, recrée la collection
        use_mock_embeddings: Si True, utilise des embeddings factices
        batch_size: Taille des batches pour l'indexation

    Returns:
        Dict avec les statistiques d'indexation
    """
    gold_dir = gold_dir or settings.gold_dir

    # Vérifier les fichiers
    chunks_path = gold_dir / "gold_rcp_chunks.parquet"
    knowledge_path = gold_dir / "gold_drug_knowledge.parquet"

    if not chunks_path.exists() and not knowledge_path.exists():
        raise FileNotFoundError(f"No Gold data found in {gold_dir}")

    # Initialiser les clients
    qdrant = get_qdrant_client()
    embeddings = get_embeddings_provider(use_mock=use_mock_embeddings)

    if not qdrant.verify_connectivity():
        raise ConnectionError("Cannot connect to Qdrant")

    # Créer la collection
    qdrant.create_collection(recreate=recreate_collection)

    stats = {"chunks_indexed": 0, "drugs_indexed": 0}

    # ═══════════════════════════════════════════════════════════════════════
    # Indexer les chunks RCP
    # ═══════════════════════════════════════════════════════════════════════
    if chunks_path.exists():
        logger.info(f"📥 Lecture des chunks RCP: {chunks_path}")

        conn = duckdb.connect()
        df = conn.execute(f"SELECT * FROM '{chunks_path}'").fetchdf()
        conn.close()

        logger.info(f"   {len(df)} chunks à indexer")

        # Traiter par batch
        for i in tqdm(range(0, len(df), batch_size), desc="Indexation chunks"):
            batch = df.iloc[i:i + batch_size]

            # Préparer les textes et métadonnées
            ids = []
            texts = []
            payloads = []

            for _, row in batch.iterrows():
                chunk_id = row["chunk_id"]
                content = row["content"]

                if not content or len(content) < 20:
                    continue

                ids.append(chunk_id)
                texts.append(content)
                payloads.append({
                    "medication_id": row["medication_id"],
                    "medication_title": row["medication_title"],
                    "section_title": row["section_title"],
                    "section_category": row["section_category"],
                    "content": content[:1000],  # Limiter pour le payload
                    "content_length": row["content_length"],
                    "doc_type": "rcp_chunk",
                })

            if not texts:
                continue

            # Générer les embeddings
            try:
                vectors = embeddings.embed_texts(texts)
                qdrant.upsert_points(ids, vectors, payloads)
                stats["chunks_indexed"] += len(ids)
            except Exception as e:
                logger.error(f"❌ Erreur batch {i}: {e}")
                continue

    # ═══════════════════════════════════════════════════════════════════════
    # Indexer les résumés de médicaments
    # ═══════════════════════════════════════════════════════════════════════
    if knowledge_path.exists():
        logger.info(f"📥 Lecture des connaissances médicaments: {knowledge_path}")

        conn = duckdb.connect()
        df = conn.execute(f"""
            SELECT id, title, full_text_search, indications, resume
            FROM '{knowledge_path}'
            WHERE resume IS NOT NULL AND resume != ''
        """).fetchdf()
        conn.close()

        logger.info(f"   {len(df)} médicaments avec résumé à indexer")

        for i in tqdm(range(0, len(df), batch_size), desc="Indexation médicaments"):
            batch = df.iloc[i:i + batch_size]

            ids = []
            texts = []
            payloads = []

            for _, row in batch.iterrows():
                drug_id = f"drug_{row['id']}"
                text = row["resume"] or row["indications"] or ""

                if not text:
                    continue

                ids.append(drug_id)
                texts.append(text)
                payloads.append({
                    "medication_id": row["id"],
                    "medication_title": row["title"],
                    "content": text[:1000],
                    "doc_type": "drug_summary",
                })

            if not texts:
                continue

            try:
                vectors = embeddings.embed_texts(texts)
                qdrant.upsert_points(ids, vectors, payloads)
                stats["drugs_indexed"] += len(ids)
            except Exception as e:
                logger.error(f"❌ Erreur batch {i}: {e}")
                continue

    # Afficher les statistiques
    logger.info("\n📊 Statistiques d'indexation:")
    for key, value in stats.items():
        logger.info(f"   - {key}: {value}")

    # Info collection
    info = qdrant.get_collection_info()
    logger.info(f"\n📊 Collection '{info['name']}':")
    logger.info(f"   - Points: {info.get('points_count', 'N/A')}")
    logger.info(f"   - Status: {info.get('status', 'N/A')}")

    return stats


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Index Gold docs in Qdrant")
    parser.add_argument("--input", type=Path, default=None, help="Gold directory path")
    parser.add_argument("--recreate", action="store_true", help="Recreate collection")
    parser.add_argument("--mock", action="store_true", help="Use mock embeddings")
    parser.add_argument("--batch", type=int, default=50, help="Batch size")
    args = parser.parse_args()

    index_gold_docs(
        gold_dir=args.input,
        recreate_collection=args.recreate,
        use_mock_embeddings=args.mock,
        batch_size=args.batch,
    )
