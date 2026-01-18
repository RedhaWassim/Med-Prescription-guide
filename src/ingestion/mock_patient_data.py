"""
Générateur de données patient fictives (mock) pour les tests.
"""

import json
import random
from datetime import datetime
from pathlib import Path
from typing import Any

from loguru import logger

from src.config import settings


# ═══════════════════════════════════════════════════════════════════════════
# Données de référence pour la génération
# ═══════════════════════════════════════════════════════════════════════════

DIAGNOSTICS = [
    {"code": "I10", "label": "Hypertension artérielle essentielle"},
    {"code": "E11", "label": "Diabète de type 2"},
    {"code": "J45", "label": "Asthme"},
    {"code": "M54", "label": "Dorsalgie"},
    {"code": "F32", "label": "Épisode dépressif"},
    {"code": "K21", "label": "Reflux gastro-œsophagien"},
    {"code": "J06", "label": "Infection aiguë des voies respiratoires supérieures"},
    {"code": "N39", "label": "Infection urinaire"},
    {"code": "L20", "label": "Dermatite atopique"},
    {"code": "G43", "label": "Migraine"},
    {"code": "M79", "label": "Douleur articulaire"},
    {"code": "R05", "label": "Toux"},
    {"code": "I25", "label": "Cardiopathie ischémique chronique"},
    {"code": "E78", "label": "Hyperlipidémie"},
    {"code": "F41", "label": "Troubles anxieux"},
]

ALLERGIES = [
    "Pénicilline",
    "Amoxicilline",
    "Sulfamides",
    "AINS",
    "Aspirine",
    "Codéine",
    "Latex",
    "Iode",
    "Produits de contraste",
    None,  # Pas d'allergie
    None,
    None,  # Plus de chances de ne pas avoir d'allergie
]

CURRENT_MEDICATIONS = [
    {"name": "Ramipril 5mg", "dci": "Ramipril"},
    {"name": "Metformine 1000mg", "dci": "Metformine"},
    {"name": "Atorvastatine 20mg", "dci": "Atorvastatine"},
    {"name": "Oméprazole 20mg", "dci": "Oméprazole"},
    {"name": "Lévothyroxine 75µg", "dci": "Lévothyroxine"},
    {"name": "Paracétamol 1000mg", "dci": "Paracétamol"},
    {"name": "Sertraline 50mg", "dci": "Sertraline"},
    {"name": "Salbutamol 100µg", "dci": "Salbutamol"},
    {"name": "Amlodipine 5mg", "dci": "Amlodipine"},
    {"name": "Bisoprolol 5mg", "dci": "Bisoprolol"},
]

CONDITIONS = [
    "Insuffisance rénale chronique",
    "Insuffisance hépatique",
    "Grossesse",
    "Allaitement",
    "Personne âgée > 75 ans",
    None,
    None,
    None,  # Plus de chances de ne pas avoir de condition
]


def generate_mock_patient(patient_id: int | None = None) -> dict[str, Any]:
    """Génère un patient fictif avec des données médicales réalistes."""
    if patient_id is None:
        patient_id = random.randint(1000, 9999)

    # Données démographiques
    age = random.randint(18, 90)
    is_female = random.choice([True, False])
    weight = random.randint(50, 120)

    # Condition spéciale basée sur l'âge/sexe
    conditions = []
    if age > 75:
        conditions.append("Personne âgée > 75 ans")

    # DFG (débit de filtration glomérulaire) - fonction rénale
    if age > 65:
        dfg = random.randint(30, 90)  # Plus probable d'avoir une IR
    else:
        dfg = random.randint(60, 120)

    if dfg < 60:
        conditions.append("Insuffisance rénale chronique")

    # Grossesse (uniquement femmes en âge de procréer)
    is_pregnant = is_female and 18 <= age <= 45 and random.random() < 0.1
    if is_pregnant:
        conditions.append("Grossesse")

    # Allaitement
    is_breastfeeding = is_female and 18 <= age <= 45 and not is_pregnant and random.random() < 0.05
    if is_breastfeeding:
        conditions.append("Allaitement")

    # Condition supplémentaire aléatoire
    extra_condition = random.choice(CONDITIONS)
    if extra_condition and extra_condition not in conditions:
        conditions.append(extra_condition)

    # Allergies (0 à 2)
    allergies = []
    for _ in range(random.randint(0, 2)):
        allergy = random.choice(ALLERGIES)
        if allergy and allergy not in allergies:
            allergies.append(allergy)

    # Médicaments en cours (0 à 4)
    current_meds = random.sample(CURRENT_MEDICATIONS, random.randint(0, 4))

    # Diagnostic principal
    diagnosis = random.choice(DIAGNOSTICS)

    return {
        "patient_id": f"PAT-{patient_id:05d}",
        "demographics": {
            "age": age,
            "sex": "F" if is_female else "M",
            "weight_kg": weight,
            "is_pregnant": is_pregnant,
            "is_breastfeeding": is_breastfeeding,
        },
        "diagnosis": diagnosis,
        "lab_results": {
            "dfg_ml_min": dfg,
            "creatinine_mg_dl": round(random.uniform(0.6, 2.0), 2),
            "asat_ui_l": random.randint(10, 80),
            "alat_ui_l": random.randint(10, 80),
        },
        "allergies": allergies,
        "current_medications": current_meds,
        "conditions": conditions,
        "created_at": datetime.now().isoformat(),
    }


def generate_mock_patients(count: int = 100, output_path: Path | None = None) -> list[dict]:
    """Génère plusieurs patients fictifs."""
    output_path = output_path or settings.sample_dir / "patients_sample.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    logger.info(f"👥 Génération de {count} patients fictifs...")

    patients = [generate_mock_patient(i) for i in range(1, count + 1)]

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(patients, f, ensure_ascii=False, indent=2)

    logger.info(f"✅ Patients générés: {output_path}")
    return patients


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Generate mock patient data")
    parser.add_argument(
        "--count",
        type=int,
        default=100,
        help="Number of patients to generate (default: 100)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output file path",
    )
    args = parser.parse_args()

    generate_mock_patients(count=args.count, output_path=args.output)
