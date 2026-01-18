"""
Configuration pytest et fixtures partagées.
"""

import json
from pathlib import Path

import pytest


@pytest.fixture
def sample_medication():
    """Un médicament factice pour les tests."""
    return {
        "_id": {"$oid": "test123"},
        "url": "https://example.com/med/123",
        "title": "Paracétamol 1000mg, comprimé",
        "medicine_details": {
            "substances_actives": ["Paracétamol"],
            "laboratoire": "Test Lab",
            "dosages": ["1000 mg"],
            "forme": "Comprimé",
        },
        "update_date": "01/01/2024",
        "sections": [
            {
                "title": "1. DENOMINATION DU MEDICAMENT",
                "content": [{"text": "Paracétamol 1000mg, comprimé", "formatting": {}}],
                "subsections": [],
            },
            {
                "title": "4. DONNEES CLINIQUES",
                "content": [],
                "subsections": [
                    {
                        "title": "4.1. Indications thérapeutiques",
                        "content": [
                            {"text": "Traitement de la douleur et de la fièvre.", "formatting": {}}
                        ],
                        "subsections": [],
                    },
                    {
                        "title": "4.3. Contre-indications",
                        "content": [
                            {"text": "Hypersensibilité au paracétamol", "formatting": {}},
                            {"text": "Insuffisance hépatique sévère", "formatting": {}},
                        ],
                        "subsections": [],
                    },
                ],
            },
        ],
        "synthesis": {
            "indications": "Traitement de la douleur et de la fièvre",
            "contre_indications": ["Hypersensibilité au paracétamol", "Insuffisance hépatique sévère"],
            "interactions": "Attention avec les anticoagulants",
            "effets_secondaires": ["Réactions cutanées rares"],
            "posologie": "1 comprimé toutes les 6 heures, max 4g/jour",
            "precautions": ["Adapter la dose en cas d'insuffisance rénale"],
            "resume": "Antalgique et antipyrétique de première intention",
            "notes": "",
        },
        "enrichment": {
            "indications": "Douleur, fièvre",
            "contre_indications": "Allergie, insuffisance hépatique",
            "interactions": "Anticoagulants",
            "effets_secondaires": "Réactions allergiques rares",
            "posologie": "1g x 3-4/jour",
            "precautions": "Insuffisance rénale",
            "resume_clinique": "Antalgique antipyrétique",
        },
    }


@pytest.fixture
def sample_medications(sample_medication):
    """Liste de médicaments factices."""
    meds = [sample_medication]

    # Ajouter un second médicament
    med2 = sample_medication.copy()
    med2["_id"] = {"$oid": "test456"}
    med2["title"] = "Ibuprofène 400mg, comprimé"
    med2["medicine_details"] = {
        "substances_actives": ["Ibuprofène"],
        "laboratoire": "Test Lab 2",
        "dosages": ["400 mg"],
        "forme": "Comprimé",
    }
    med2["synthesis"] = {
        "indications": "Douleur, inflammation",
        "contre_indications": ["Grossesse 3e trimestre", "Ulcère gastrique", "Insuffisance rénale sévère"],
        "interactions": "Anticoagulants, lithium, méthotrexate",
        "effets_secondaires": ["Troubles digestifs", "Ulcère"],
        "posologie": "400mg x 3/jour aux repas",
        "precautions": ["Hydratation", "Durée courte"],
        "resume": "AINS pour douleur et inflammation",
        "notes": "",
    }
    meds.append(med2)

    return meds


@pytest.fixture
def sample_patient_case():
    """Un cas patient factice."""
    return {
        "diagnosis": "Céphalées de tension",
        "current_medications": ["Oméprazole 20mg"],
        "allergies": ["Aspirine"],
        "conditions": [],
        "lab_results": {"dfg_ml_min": 90},
        "age": 35,
        "weight_kg": 70,
        "is_pregnant": False,
        "is_breastfeeding": False,
    }


@pytest.fixture
def temp_data_dir(tmp_path):
    """Répertoire temporaire pour les données de test."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "bronze").mkdir()
    (data_dir / "silver").mkdir()
    (data_dir / "gold").mkdir()
    (data_dir / "sample").mkdir()
    return data_dir


@pytest.fixture
def sample_json_file(temp_data_dir, sample_medications):
    """Fichier JSON de test avec des médicaments."""
    json_path = temp_data_dir / "sample" / "test_medications.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(sample_medications, f, ensure_ascii=False)
    return json_path
