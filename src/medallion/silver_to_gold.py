"""
Transformation Silver → Gold.
Crée des vues agrégées optimisées pour la prescription et le graphe.
"""

from pathlib import Path

import duckdb
from loguru import logger

from src.config import settings
from src.medallion.duckdb_utils import get_duckdb_connection


def silver_to_gold(
    input_dir: Path | None = None,
    output_to_minio: bool = False,
) -> tuple[Path, Path, Path]:
    """
    Transforme les tables Silver en vues Gold.

    Args:
        input_dir: Répertoire contenant les fichiers Silver Parquet
        output_to_minio: Si True, upload vers MinIO Gold

    Returns:
        Tuple (path_drug_knowledge, path_drug_for_graph, path_rcp_chunks)
    """
    input_dir = input_dir or settings.silver_dir
    settings.gold_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"📥 Lecture des données Silver: {input_dir}")

    with get_duckdb_connection() as conn:
        # Charger les tables Silver
        silver_med_path = input_dir / "silver_medicament.parquet"
        silver_rcp_path = input_dir / "silver_rcp_section.parquet"

        if not silver_med_path.exists():
            raise FileNotFoundError(f"Silver medicament not found: {silver_med_path}")

        conn.execute(f"CREATE TABLE silver_medicament AS SELECT * FROM '{silver_med_path}'")
        logger.info(f"   Chargé: silver_medicament")

        has_rcp = silver_rcp_path.exists()
        if has_rcp:
            conn.execute(f"CREATE TABLE silver_rcp_section AS SELECT * FROM '{silver_rcp_path}'")
            logger.info(f"   Chargé: silver_rcp_section")

        # ═══════════════════════════════════════════════════════════════════
        # GOLD 1: gold_drug_knowledge
        # Vue dénormalisée complète pour chaque médicament
        # ═══════════════════════════════════════════════════════════════════
        logger.info("🔄 Création de gold_drug_knowledge...")

        conn.execute("""
            CREATE TABLE gold_drug_knowledge AS
            SELECT
                id,
                title,
                url,
                update_date,

                -- Substances actives (flatten array to string)
                array_to_string(substances_actives, ', ') AS substances_actives_str,
                substances_actives,

                -- Détails
                laboratoire,
                array_to_string(dosages, ', ') AS dosages_str,
                dosages,
                forme,

                -- Clinique
                indications,
                array_to_string(contre_indications, ' | ') AS contre_indications_str,
                contre_indications,
                len(contre_indications) AS nb_contre_indications,

                interactions,

                array_to_string(effets_secondaires, ' | ') AS effets_secondaires_str,
                effets_secondaires,
                len(effets_secondaires) AS nb_effets_secondaires,

                posologie,

                array_to_string(precautions, ' | ') AS precautions_str,
                precautions,
                len(precautions) AS nb_precautions,

                resume,
                notes,

                -- Texte complet pour recherche full-text
                CONCAT_WS(' ',
                    title,
                    array_to_string(substances_actives, ' '),
                    indications,
                    array_to_string(contre_indications, ' '),
                    interactions,
                    posologie,
                    resume
                ) AS full_text_search

            FROM silver_medicament
        """)

        output_knowledge = settings.gold_dir / "gold_drug_knowledge.parquet"
        conn.execute(f"COPY gold_drug_knowledge TO '{output_knowledge}' (FORMAT PARQUET)")
        logger.info(f"✅ Écrit: {output_knowledge}")

        # ═══════════════════════════════════════════════════════════════════
        # GOLD 2: gold_drug_for_graph
        # Format optimisé pour créer le graphe Neo4j
        # ═══════════════════════════════════════════════════════════════════
        logger.info("🔄 Création de gold_drug_for_graph...")

        conn.execute("""
            CREATE TABLE gold_drug_for_graph AS
            SELECT
                id AS drug_id,
                title AS drug_name,
                substances_actives,
                forme,
                laboratoire,

                -- Pour les relations TREATS (indications)
                indications AS treats_text,

                -- Pour les relations CONTRAINDICATED_FOR
                contre_indications AS contraindicated_conditions,

                -- Pour les relations INTERACTS_WITH
                interactions AS interactions_text,

                -- Métadonnées
                url AS source_url

            FROM silver_medicament
            WHERE id IS NOT NULL AND id != ''
        """)

        output_graph = settings.gold_dir / "gold_drug_for_graph.parquet"
        conn.execute(f"COPY gold_drug_for_graph TO '{output_graph}' (FORMAT PARQUET)")
        logger.info(f"✅ Écrit: {output_graph}")

        # ═══════════════════════════════════════════════════════════════════
        # GOLD 3: gold_rcp_chunks
        # Sections RCP découpées pour l'indexation vectorielle
        # ═══════════════════════════════════════════════════════════════════
        output_chunks = None
        if has_rcp:
            logger.info("🔄 Création de gold_rcp_chunks...")

            conn.execute("""
                CREATE TABLE gold_rcp_chunks AS
                SELECT
                    medication_id,
                    medication_title,
                    section_title,
                    parent_section,
                    content,
                    content_length,

                    -- Chunk ID pour Qdrant
                    CONCAT(medication_id, '_', ROW_NUMBER() OVER (PARTITION BY medication_id)) AS chunk_id,

                    -- Catégorisation de la section
                    CASE
                        WHEN section_title LIKE '%indication%' THEN 'indication'
                        WHEN section_title LIKE '%contre-indication%' THEN 'contre_indication'
                        WHEN section_title LIKE '%interaction%' THEN 'interaction'
                        WHEN section_title LIKE '%posologie%' THEN 'posologie'
                        WHEN section_title LIKE '%effet%' THEN 'effet_indesirable'
                        WHEN section_title LIKE '%grossesse%' OR section_title LIKE '%allaitement%' THEN 'grossesse_allaitement'
                        WHEN section_title LIKE '%précaution%' OR section_title LIKE '%mise en garde%' THEN 'precaution'
                        ELSE 'autre'
                    END AS section_category

                FROM silver_rcp_section
                WHERE content IS NOT NULL AND content != ''
                  AND content_length > 20  -- Filtrer les contenus trop courts
            """)

            output_chunks = settings.gold_dir / "gold_rcp_chunks.parquet"
            conn.execute(f"COPY gold_rcp_chunks TO '{output_chunks}' (FORMAT PARQUET)")
            logger.info(f"✅ Écrit: {output_chunks}")

        # ═══════════════════════════════════════════════════════════════════
        # Statistiques
        # ═══════════════════════════════════════════════════════════════════
        count_knowledge = conn.execute("SELECT COUNT(*) FROM gold_drug_knowledge").fetchone()[0]
        count_graph = conn.execute("SELECT COUNT(*) FROM gold_drug_for_graph").fetchone()[0]

        logger.info(f"\n📊 Statistiques Gold:")
        logger.info(f"   - gold_drug_knowledge: {count_knowledge} médicaments")
        logger.info(f"   - gold_drug_for_graph: {count_graph} entrées")

        if has_rcp:
            count_chunks = conn.execute("SELECT COUNT(*) FROM gold_rcp_chunks").fetchone()[0]
            logger.info(f"   - gold_rcp_chunks: {count_chunks} chunks")

            # Distribution par catégorie
            categories = conn.execute("""
                SELECT section_category, COUNT(*) as count
                FROM gold_rcp_chunks
                GROUP BY section_category
                ORDER BY count DESC
            """).fetchall()
            logger.info("   Distribution par catégorie:")
            for cat, count in categories:
                logger.info(f"      - {cat}: {count}")

    # Upload vers MinIO si demandé
    if output_to_minio:
        from src.ingestion.minio_client import get_minio_client

        client = get_minio_client()
        client.upload_parquet(settings.bucket_gold, "gold_drug_knowledge.parquet", output_knowledge)
        client.upload_parquet(settings.bucket_gold, "gold_drug_for_graph.parquet", output_graph)
        if output_chunks:
            client.upload_parquet(settings.bucket_gold, "gold_rcp_chunks.parquet", output_chunks)

    return output_knowledge, output_graph, output_chunks


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Transform Silver to Gold")
    parser.add_argument("--input", type=Path, default=None, help="Input Silver directory")
    parser.add_argument("--minio", action="store_true", help="Output to MinIO")
    args = parser.parse_args()

    silver_to_gold(input_dir=args.input, output_to_minio=args.minio)
