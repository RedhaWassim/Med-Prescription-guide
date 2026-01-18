"""
Transformation Bronze → Silver.
Lit le JSON brut de médicaments et crée des tables normalisées.
"""

import json
import ijson
from pathlib import Path
from typing import Any

import duckdb
from loguru import logger
from tqdm import tqdm

from src.config import settings
from src.medallion.duckdb_utils import get_duckdb_connection, write_parquet_to_minio
import pandas as pd

def extract_text_from_content(content: list[dict]) -> str:
    """Extrait le texte d'une liste de blocs de contenu RCP."""
    if not content:
        return ""
    return "\n".join(
        item.get("text", "").strip()
        for item in content
        if item.get("text", "").strip()
    )


def extract_section_text(sections: list[dict], section_prefix: str) -> str:
    """Extrait le texte d'une section RCP par son préfixe (ex: '4.1')."""
    for section in sections:
        title = section.get("title", "")
        if title.startswith(section_prefix):
            text = extract_text_from_content(section.get("content", []))
            # Chercher aussi dans les subsections
            for subsection in section.get("subsections", []):
                if subsection.get("title", "").startswith(section_prefix):
                    text += "\n" + extract_text_from_content(subsection.get("content", []))
            return text

        # Chercher dans les subsections
        for subsection in section.get("subsections", []):
            if subsection.get("title", "").startswith(section_prefix):
                return extract_text_from_content(subsection.get("content", []))

    return ""


def transform_medication(med: dict) -> dict[str, Any]:
    """Transforme un médicament brut en format Silver."""
    med_id = med.get("_id", {}).get("$oid", "")
    details = med.get("medicine_details", {})
    synthesis = med.get("synthesis", {})
    enrichment = med.get("enrichment", {})

    return {
        # Identifiants
        "id": med_id,
        "title": med.get("title", ""),
        "url": med.get("url", ""),
        "update_date": med.get("update_date", ""),

        # Détails du médicament
        "substances_actives": details.get("substances_actives", []),
        "laboratoire": details.get("laboratoire", ""),
        "dosages": details.get("dosages", []),
        "forme": details.get("forme", ""),

        # Synthesis (données structurées)
        "indications": synthesis.get("indications", "") or enrichment.get("indications", ""),
        "contre_indications": synthesis.get("contre_indications", []),
        "interactions": synthesis.get("interactions", "") or enrichment.get("interactions", ""),
        "effets_secondaires": synthesis.get("effets_secondaires", []),
        "posologie": synthesis.get("posologie", "") or enrichment.get("posologie", ""),
        "precautions": synthesis.get("precautions", []),
        "resume": synthesis.get("resume", "") or enrichment.get("resume_clinique", ""),
        "notes": synthesis.get("notes", ""),
    }


def transform_rcp_sections(med: dict) -> list[dict[str, Any]]:
    """Extrait les sections RCP pour l'indexation vectorielle."""
    med_id = med.get("_id", {}).get("$oid", "")
    title = med.get("title", "")
    sections = med.get("sections", [])

    rcp_sections = []

    def process_section(section: dict, parent_title: str = ""):
        section_title = section.get("title", "")
        content = extract_text_from_content(section.get("content", []))

        if content:
            rcp_sections.append({
                "medication_id": med_id,
                "medication_title": title,
                "section_title": section_title,
                "parent_section": parent_title,
                "content": content,
                "content_length": len(content),
            })

        # Traiter les sous-sections
        for subsection in section.get("subsections", []):
            process_section(subsection, section_title)

    for section in sections:
        process_section(section)

    return rcp_sections


def bronze_to_silver(
    input_path: Path | None = None,
    use_minio: bool = False,          # pas encore utilisé ici
    output_to_minio: bool = False,
) -> tuple[Path, Path | None]:
    """
    Transforme les données Bronze en tables Silver, en streaming avec ijson.

    Args:
        input_path: Chemin vers le JSON source (default: sample)
        use_minio: (réservé pour plus tard) lire depuis MinIO Bronze
        output_to_minio: Si True, écrit vers MinIO Silver

    Returns:
        Tuple (path_medicaments, path_rcp_sections)
    """
    # 1) Déterminer la source
    if input_path is None:
        input_path = settings.sample_dir / "medications_sample.json"

    if not input_path.exists():
        raise FileNotFoundError(f"Source not found: {input_path}")

    logger.info(f"📥 Lecture des données Bronze (streaming): {input_path}")

    # 2) Transformation en streaming
    silver_medications: list[dict[str, Any]] = []
    silver_rcp_sections: list[dict[str, Any]] = []

    with open(input_path, "rb") as f:
        # JSON de la forme: [ {med1}, {med2}, ... ]
        meds_iter = ijson.items(f, "item")

        for med in tqdm(meds_iter, desc="Transformation Bronze → Silver (streaming)"):
            silver_medications.append(transform_medication(med))
            silver_rcp_sections.extend(transform_rcp_sections(med))

    logger.info(f"   {len(silver_medications)} médicaments transformés")
    logger.info(f"   {len(silver_rcp_sections)} sections RCP extraites")

    # 3) Création des fichiers Parquet avec DuckDB
    settings.silver_dir.mkdir(parents=True, exist_ok=True)


    with get_duckdb_connection() as conn:
        # convertir en DataFrame
        df_meds = pd.DataFrame(silver_medications)
        conn.register("meds_df", df_meds)
        conn.execute("CREATE TABLE silver_medicament AS SELECT * FROM meds_df")
        output_meds = settings.silver_dir / "silver_medicament.parquet"
        conn.execute(f"COPY silver_medicament TO '{output_meds}' (FORMAT PARQUET)")
        logger.info(f"✅ Écrit: {output_meds}")

        if silver_rcp_sections:
            df_rcp = pd.DataFrame(silver_rcp_sections)
            conn.register("rcp_df", df_rcp)
            conn.execute("CREATE TABLE silver_rcp_section AS SELECT * FROM rcp_df")
            output_rcp = settings.silver_dir / "silver_rcp_section.parquet"
            conn.execute(f"COPY silver_rcp_section TO '{output_rcp}' (FORMAT PARQUET)")
            logger.info(f"✅ Écrit: {output_rcp}")
        else:
            output_rcp = None

        # Stats
        count_meds = conn.execute(
            "SELECT COUNT(*) FROM silver_medicament"
        ).fetchone()[0]
        logger.info("\n📊 Statistiques Silver:")
        logger.info(f"   - Médicaments: {count_meds}")

        if silver_rcp_sections:
            count_sections = conn.execute(
                "SELECT COUNT(*) FROM silver_rcp_section"
            ).fetchone()[0]
            logger.info(f"   - Sections RCP: {count_sections}")

    # 4) Upload vers MinIO si demandé
    if output_to_minio:
        from src.ingestion.minio_client import get_minio_client

        client = get_minio_client()
        client.upload_parquet(
            settings.bucket_silver,
            "silver_medicament.parquet",
            output_meds,
        )
        if output_rcp:
            client.upload_parquet(
                settings.bucket_silver,
                "silver_rcp_section.parquet",
                output_rcp,
            )

    return output_meds, output_rcp



# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Transform Bronze to Silver")
    parser.add_argument("--input", type=Path, default=None, help="Input JSON path")
    parser.add_argument("--minio", action="store_true", help="Output to MinIO")
    args = parser.parse_args()

    bronze_to_silver(input_path=args.input, output_to_minio=args.minio)
