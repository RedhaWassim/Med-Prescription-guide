"""
Script pour extraire un échantillon du fichier JSON de médicaments.
Utile pour les tests initiaux sans charger les 1.8 Go de données.
"""

import json
from pathlib import Path

import orjson
from loguru import logger
from tqdm import tqdm

from src.config import settings


def extract_sample(
    input_path: Path | None = None,
    output_path: Path | None = None,
    count: int = 1000,
) -> Path:
    """
    Extrait un échantillon de médicaments du fichier JSON complet.

    Args:
        input_path: Chemin vers le fichier JSON source (default: settings.raw_medicines_json)
        output_path: Chemin de sortie pour l'échantillon
        count: Nombre de médicaments à extraire

    Returns:
        Path vers le fichier échantillon créé
    """
    input_path = input_path or settings.raw_medicines_json
    output_path = output_path or settings.sample_dir / "medications_sample.json"

    # Créer le dossier de sortie
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(f"📊 Extraction de {count} médicaments depuis {input_path}")

    # Pour un gros fichier JSON array, on lit ligne par ligne
    # Le fichier commence par '[' et chaque objet est sur plusieurs lignes
    medications = []
    current_obj = ""
    bracket_count = 0
    in_object = False

    with open(input_path, "r", encoding="utf-8") as f:
        # Skip le premier '['
        first_char = f.read(1)
        if first_char != "[":
            f.seek(0)

        for line in tqdm(f, desc="Lecture du fichier", unit=" lignes"):
            # Compter les accolades pour détecter les objets complets
            for char in line:
                if char == "{":
                    bracket_count += 1
                    in_object = True
                elif char == "}":
                    bracket_count -= 1

                if in_object:
                    current_obj += char

                # Objet complet détecté
                if in_object and bracket_count == 0:
                    try:
                        # Parser l'objet JSON
                        med = orjson.loads(current_obj)
                        medications.append(med)

                        if len(medications) >= count:
                            break
                    except orjson.JSONDecodeError:
                        pass  # Ignorer les erreurs de parsing

                    current_obj = ""
                    in_object = False

            if len(medications) >= count:
                break

    logger.info(f"✅ {len(medications)} médicaments extraits")

    # Sauvegarder l'échantillon
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(medications, f, ensure_ascii=False, indent=2)

    logger.info(f"💾 Échantillon sauvegardé: {output_path}")
    logger.info(f"   Taille: {output_path.stat().st_size / 1024 / 1024:.2f} Mo")

    return output_path


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Extract medication sample")
    parser.add_argument(
        "--count",
        type=int,
        default=1000,
        help="Number of medications to extract (default: 1000)",
    )
    parser.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Input JSON file path",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output sample file path",
    )
    args = parser.parse_args()

    extract_sample(
        input_path=args.input,
        output_path=args.output,
        count=args.count,
    )
