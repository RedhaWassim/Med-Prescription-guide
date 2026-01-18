"""
Construction du graphe de connaissances Neo4j à partir des données Gold.
"""

import re
from pathlib import Path
from typing import Any

import duckdb
from loguru import logger
from tqdm import tqdm

from src.config import settings
from src.graph.neo4j_client import get_neo4j_client


def extract_conditions_from_text(text: str) -> list[str]:
    """
    Extrait les conditions médicales d'un texte de contre-indications.
    Simple extraction basée sur des patterns communs.
    """
    if not text:
        return []

    # Patterns courants de conditions
    conditions = set()

    # Patterns explicites
    patterns = [
        r"grossesse",
        r"allaitement",
        r"insuffisance r[ée]nale",
        r"insuffisance h[ée]patique",
        r"insuffisance cardiaque",
        r"hypersensibilit[ée]",
        r"allergie",
        r"enfant(?:s)? de moins de \d+ ans?",
        r"nourrisson",
        r"nouveau-n[ée]",
        r"personne [âa]g[ée]e",
        r"diab[èe]te",
        r"hypertension",
        r"asthme",
        r"glaucome",
        r"[ée]pilepsie",
    ]

    text_lower = text.lower()
    for pattern in patterns:
        if re.search(pattern, text_lower):
            match = re.search(pattern, text_lower)
            if match:
                conditions.add(match.group(0).capitalize())

    return list(conditions)


def build_graph_from_gold(
    gold_dir: Path | None = None,
    clear_existing: bool = False,
    batch_size: int = 100,
) -> dict[str, int]:
    """
    Construit le graphe Neo4j à partir des données Gold.

    Args:
        gold_dir: Répertoire contenant les fichiers Gold Parquet
        clear_existing: Si True, supprime le graphe existant
        batch_size: Taille des batches pour l'insertion

    Returns:
        Dict avec les statistiques de création
    """
    gold_dir = gold_dir or settings.gold_dir
    gold_path = gold_dir / "gold_drug_for_graph.parquet"

    if not gold_path.exists():
        raise FileNotFoundError(f"Gold data not found: {gold_path}")

    logger.info(f"📥 Lecture des données Gold: {gold_path}")

    # Charger les données avec DuckDB
    conn = duckdb.connect()
    df = conn.execute(f"SELECT * FROM '{gold_path}'").fetchdf()
    conn.close()

    logger.info(f"   {len(df)} médicaments à traiter")

    # Initialiser Neo4j
    client = get_neo4j_client()

    if not client.verify_connectivity():
        raise ConnectionError("Cannot connect to Neo4j")

    if clear_existing:
        client.clear_database()

    # Créer les contraintes et index
    client.create_constraints()
    client.create_indexes()

    # Statistiques
    stats = {
        "drugs_created": 0,
        "diseases_created": 0,
        "conditions_created": 0,
        "treats_relations": 0,
        "contraindicated_relations": 0,
    }

    # Ensemble pour éviter les doublons
    created_diseases = set()
    created_conditions = set()

    logger.info("🔄 Construction du graphe...")

    # Traiter par batch
    for idx, row in tqdm(df.iterrows(), total=len(df), desc="Création des nœuds"):
        drug_id = row["drug_id"]
        drug_name = row["drug_name"]
        substances = row["substances_actives"] if row["substances_actives"] else []
        forme = row["forme"] or ""
        laboratoire = row["laboratoire"] or ""
        treats_text = row["treats_text"] or ""
        ci_list = row["contraindicated_conditions"] if row["contraindicated_conditions"] else []

        # ═══════════════════════════════════════════════════════════════════
        # Créer le nœud Drug
        # ═══════════════════════════════════════════════════════════════════
        client.run_write("""
            MERGE (d:Drug {drug_id: $drug_id})
            SET d.name = $name,
                d.substances = $substances,
                d.forme = $forme,
                d.laboratoire = $laboratoire,
                d.source_url = $url
        """, {
            "drug_id": drug_id,
            "name": drug_name,
            "substances": substances if isinstance(substances, list) else [substances],
            "forme": forme,
            "laboratoire": laboratoire,
            "url": row.get("source_url", ""),
        })
        stats["drugs_created"] += 1

        # ═══════════════════════════════════════════════════════════════════
        # Créer les relations TREATS (Drug -> Disease)
        # ═══════════════════════════════════════════════════════════════════
        if treats_text:
            # Simplification: on crée un nœud Disease avec le texte d'indication
            # Dans une version plus avancée, on parserait les indications individuelles
            disease_name = treats_text[:200]  # Limiter la longueur

            if disease_name not in created_diseases:
                client.run_write("""
                    MERGE (dis:Disease {name: $name})
                    SET dis.full_text = $full_text
                """, {
                    "name": disease_name,
                    "full_text": treats_text,
                })
                created_diseases.add(disease_name)
                stats["diseases_created"] += 1

            client.run_write("""
                MATCH (d:Drug {drug_id: $drug_id})
                MATCH (dis:Disease {name: $disease_name})
                MERGE (d)-[:TREATS]->(dis)
            """, {
                "drug_id": drug_id,
                "disease_name": disease_name,
            })
            stats["treats_relations"] += 1

        # ═══════════════════════════════════════════════════════════════════
        # Créer les relations CONTRAINDICATED_FOR (Drug -> Condition)
        # ═══════════════════════════════════════════════════════════════════
        for ci in ci_list:
            if not ci:
                continue

            condition_name = ci.strip()[:100]

            if condition_name not in created_conditions:
                client.run_write("""
                    MERGE (c:Condition {name: $name})
                """, {"name": condition_name})
                created_conditions.add(condition_name)
                stats["conditions_created"] += 1

            client.run_write("""
                MATCH (d:Drug {drug_id: $drug_id})
                MATCH (c:Condition {name: $condition_name})
                MERGE (d)-[:CONTRAINDICATED_FOR]->(c)
            """, {
                "drug_id": drug_id,
                "condition_name": condition_name,
            })
            stats["contraindicated_relations"] += 1

    # Afficher les statistiques
    logger.info("\n📊 Statistiques du graphe créé:")
    for key, value in stats.items():
        logger.info(f"   - {key}: {value}")

    client.close()
    return stats


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build Neo4j graph from Gold data")
    parser.add_argument("--input", type=Path, default=None, help="Gold directory path")
    parser.add_argument("--clear", action="store_true", help="Clear existing graph")
    args = parser.parse_args()

    build_graph_from_gold(gold_dir=args.input, clear_existing=args.clear)
