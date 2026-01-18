"""
Script pour charger les données scrapées (JSON) vers MinIO (layer Bronze).
"""

from datetime import datetime
from pathlib import Path

from loguru import logger

from src.config import settings
from src.ingestion.minio_client import get_minio_client


def load_medications_to_bronze(
    json_path: Path | None = None,
    use_sample: bool = True,
) -> str:
    """
    Charge le fichier JSON de médicaments vers le bucket Bronze de MinIO.

    Args:
        json_path: Chemin vers le fichier JSON (default: sample ou full)
        use_sample: Si True, utilise l'échantillon au lieu du fichier complet

    Returns:
        Object name dans MinIO
    """
    # Déterminer le fichier source
    if json_path is None:
        if use_sample:
            json_path = settings.sample_dir / "medications_sample.json"
            if not json_path.exists():
                logger.error(
                    f"❌ Échantillon non trouvé: {json_path}\n"
                    "   Exécutez d'abord: make sample"
                )
                raise FileNotFoundError(f"Sample not found: {json_path}")
        else:
            json_path = settings.raw_medicines_json

    if not json_path.exists():
        raise FileNotFoundError(f"File not found: {json_path}")

    # Générer le nom de l'objet avec timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    object_name = f"medications/medications_{timestamp}.json"

    logger.info(f"📤 Upload vers MinIO Bronze: {json_path.name}")
    logger.info(f"   Taille: {json_path.stat().st_size / 1024 / 1024:.2f} Mo")

    # Upload vers MinIO
    client = get_minio_client()
    client.upload_file(
        bucket=settings.bucket_bronze,
        object_name=object_name,
        file_path=json_path,
        content_type="application/json",
    )

    # Créer aussi un lien "latest"
    client.upload_file(
        bucket=settings.bucket_bronze,
        object_name="medications/latest.json",
        file_path=json_path,
        content_type="application/json",
    )

    logger.info(f"✅ Upload terminé: {settings.bucket_bronze}/{object_name}")
    return object_name


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Load medications to MinIO Bronze")
    parser.add_argument(
        "--file",
        type=Path,
        default=None,
        help="JSON file path to upload",
    )
    parser.add_argument(
        "--full",
        action="store_true",
        help="Use full dataset instead of sample",
    )
    args = parser.parse_args()

    load_medications_to_bronze(
        json_path=args.file,
        use_sample=not args.full,
    )
