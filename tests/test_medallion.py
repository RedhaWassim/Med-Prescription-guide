"""
Tests pour le module Medallion (transformations Bronze → Silver → Gold).
"""

import json
from pathlib import Path

import pytest


class TestBronzeToSilver:
    """Tests pour la transformation Bronze → Silver."""

    def test_transform_medication(self, sample_medication):
        """Test la transformation d'un médicament."""
        from src.medallion.bronze_to_silver import transform_medication

        result = transform_medication(sample_medication)

        assert result["id"] == "test123"
        assert result["title"] == "Paracétamol 1000mg, comprimé"
        assert result["substances_actives"] == ["Paracétamol"]
        assert result["laboratoire"] == "Test Lab"
        assert result["forme"] == "Comprimé"
        assert "douleur" in result["indications"].lower()
        assert len(result["contre_indications"]) == 2
        assert result["posologie"] != ""

    def test_transform_rcp_sections(self, sample_medication):
        """Test l'extraction des sections RCP."""
        from src.medallion.bronze_to_silver import transform_rcp_sections

        sections = transform_rcp_sections(sample_medication)

        assert len(sections) > 0
        assert all("medication_id" in s for s in sections)
        assert all("section_title" in s for s in sections)
        assert all("content" in s for s in sections)

    def test_bronze_to_silver_full(self, sample_json_file, temp_data_dir, monkeypatch):
        """Test la transformation complète Bronze → Silver."""
        from src.medallion.bronze_to_silver import bronze_to_silver

        # Patcher le settings pour utiliser le répertoire temporaire
        from src.config import settings
        monkeypatch.setattr(settings, "silver_dir", temp_data_dir / "silver")

        # Exécuter la transformation
        output_meds, output_rcp = bronze_to_silver(input_path=sample_json_file)

        # Vérifier les fichiers créés
        assert output_meds.exists()
        assert output_meds.suffix == ".parquet"

        # Vérifier le contenu avec DuckDB
        import duckdb
        conn = duckdb.connect()
        df = conn.execute(f"SELECT * FROM '{output_meds}'").fetchdf()
        conn.close()

        assert len(df) == 2  # 2 médicaments dans la fixture
        assert "id" in df.columns
        assert "title" in df.columns
        assert "indications" in df.columns


class TestSilverToGold:
    """Tests pour la transformation Silver → Gold."""

    def test_silver_to_gold_creates_files(self, sample_json_file, temp_data_dir, monkeypatch):
        """Test que Silver → Gold crée les fichiers attendus."""
        from src.medallion.bronze_to_silver import bronze_to_silver
        from src.medallion.silver_to_gold import silver_to_gold
        from src.config import settings

        # Patcher les settings
        monkeypatch.setattr(settings, "silver_dir", temp_data_dir / "silver")
        monkeypatch.setattr(settings, "gold_dir", temp_data_dir / "gold")

        # Bronze → Silver d'abord
        bronze_to_silver(input_path=sample_json_file)

        # Puis Silver → Gold
        output_knowledge, output_graph, output_chunks = silver_to_gold()

        # Vérifier les fichiers
        assert output_knowledge.exists()
        assert output_graph.exists()

        # Vérifier le contenu de gold_drug_knowledge
        import duckdb
        conn = duckdb.connect()
        df = conn.execute(f"SELECT * FROM '{output_knowledge}'").fetchdf()
        conn.close()

        assert len(df) == 2
        assert "full_text_search" in df.columns
        assert "substances_actives_str" in df.columns


class TestExtractTextFromContent:
    """Tests pour l'extraction de texte."""

    def test_extract_text_from_content(self):
        """Test l'extraction de texte des blocs de contenu."""
        from src.medallion.bronze_to_silver import extract_text_from_content

        content = [
            {"text": "Première ligne", "formatting": {}},
            {"text": "Deuxième ligne", "formatting": {}},
            {"text": "", "formatting": {}},  # Vide, doit être ignoré
        ]

        result = extract_text_from_content(content)

        assert "Première ligne" in result
        assert "Deuxième ligne" in result
        assert result.count("\n") == 1  # Une seule séparation

    def test_extract_text_empty_content(self):
        """Test avec contenu vide."""
        from src.medallion.bronze_to_silver import extract_text_from_content

        assert extract_text_from_content([]) == ""
        assert extract_text_from_content(None) == ""
