"""
Tests pour le module Vectorstore (Qdrant + Embeddings).
"""

import pytest


class TestEmbeddings:
    """Tests pour les embeddings."""

    def test_mock_embeddings_dimension(self):
        """Test que MockEmbeddings retourne la bonne dimension."""
        from src.vectorstore.embeddings import MockEmbeddings

        embeddings = MockEmbeddings(dimension=384)
        assert embeddings.dimension == 384

        vector = embeddings.embed_text("Test")
        assert len(vector) == 384

    def test_mock_embeddings_deterministic(self):
        """Test que MockEmbeddings est déterministe."""
        from src.vectorstore.embeddings import MockEmbeddings

        embeddings = MockEmbeddings()

        vec1 = embeddings.embed_text("Hello world")
        vec2 = embeddings.embed_text("Hello world")

        assert vec1 == vec2

    def test_mock_embeddings_different_texts(self):
        """Test que des textes différents donnent des vecteurs différents."""
        from src.vectorstore.embeddings import MockEmbeddings

        embeddings = MockEmbeddings()

        vec1 = embeddings.embed_text("Hello")
        vec2 = embeddings.embed_text("Goodbye")

        assert vec1 != vec2

    def test_embed_texts_batch(self):
        """Test l'embedding de plusieurs textes."""
        from src.vectorstore.embeddings import MockEmbeddings

        embeddings = MockEmbeddings(dimension=128)
        texts = ["Hello", "World", "Test"]

        vectors = embeddings.embed_texts(texts)

        assert len(vectors) == 3
        assert all(len(v) == 128 for v in vectors)


class TestQdrantClient:
    """Tests pour le client Qdrant (unitaires)."""

    def test_get_qdrant_client(self):
        """Test l'instanciation du client."""
        from src.vectorstore.qdrant_client import get_qdrant_client

        client = get_qdrant_client()
        assert client is not None
        assert client.collection_name != ""

    def test_collection_info_not_exists(self):
        """Test get_collection_info quand la collection n'existe pas."""
        # Ce test nécessite Qdrant, on le skip
        pytest.skip("Requires Qdrant connection")


class TestEmbeddingsProvider:
    """Tests pour le factory d'embeddings."""

    def test_get_embeddings_provider_mock(self):
        """Test l'obtention du provider mock."""
        from src.vectorstore.embeddings import get_embeddings_provider, MockEmbeddings

        provider = get_embeddings_provider(use_mock=True)
        assert isinstance(provider, MockEmbeddings)

    def test_get_embeddings_provider_default(self):
        """Test le provider par défaut (HuggingFace)."""
        from src.vectorstore.embeddings import get_embeddings_provider, HuggingFaceInferenceEmbeddings

        # Sans mock, devrait retourner HuggingFace
        provider = get_embeddings_provider(use_mock=False)
        assert isinstance(provider, HuggingFaceInferenceEmbeddings)
