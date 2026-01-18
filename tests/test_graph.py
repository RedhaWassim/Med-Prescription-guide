"""
Tests pour le module Graph (Neo4j).
"""

import pytest


class TestNeo4jClient:
    """Tests pour le client Neo4j (unitaires, sans connexion)."""

    def test_get_neo4j_client(self):
        """Test l'instanciation du client."""
        from src.graph.neo4j_client import get_neo4j_client

        client = get_neo4j_client()
        assert client is not None
        # Ne pas tester la connexion réelle ici

    def test_stats_format(self):
        """Test que get_stats retourne le bon format."""
        # Ce test nécessite une connexion, on le skip si pas disponible
        pytest.skip("Requires Neo4j connection")


class TestBuildGraph:
    """Tests pour la construction du graphe."""

    def test_extract_conditions_from_text(self):
        """Test l'extraction de conditions d'un texte."""
        from src.graph.build_graph_from_gold import extract_conditions_from_text

        text = "Contre-indiqué en cas de grossesse et d'insuffisance rénale sévère"
        conditions = extract_conditions_from_text(text)

        assert "Grossesse" in conditions
        assert any("insuffisance" in c.lower() for c in conditions)

    def test_extract_conditions_empty(self):
        """Test avec texte vide."""
        from src.graph.build_graph_from_gold import extract_conditions_from_text

        assert extract_conditions_from_text("") == []
        assert extract_conditions_from_text(None) == []

    def test_extract_conditions_no_match(self):
        """Test avec texte sans conditions reconnues."""
        from src.graph.build_graph_from_gold import extract_conditions_from_text

        result = extract_conditions_from_text("Prendre avec un verre d'eau")
        assert result == []
