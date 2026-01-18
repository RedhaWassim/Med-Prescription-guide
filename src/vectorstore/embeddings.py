"""
Module d'embeddings utilisant l'API HuggingFace Inference (sans téléchargement de modèle).
Alternative: utilisation locale avec sentence-transformers si disponible.
"""

from abc import ABC, abstractmethod
from typing import Any

import requests
from loguru import logger

from src.config import settings


class EmbeddingProvider(ABC):
    """Interface abstraite pour les providers d'embeddings."""

    @abstractmethod
    def embed_text(self, text: str) -> list[float]:
        """Génère l'embedding d'un texte."""
        pass

    @abstractmethod
    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Génère les embeddings de plusieurs textes."""
        pass

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Retourne la dimension des embeddings."""
        pass


class HuggingFaceInferenceEmbeddings(EmbeddingProvider):
    """
    Embeddings via l'API HuggingFace Inference.
    Gratuit, pas de téléchargement de modèle.

    Note: Rate limité sans token API.
    """

    API_URL = "https://api-inference.huggingface.co/pipeline/feature-extraction/"

    def __init__(self, model_id: str | None = None, api_token: str | None = None):
        self.model_id = model_id or settings.embeddings_model
        self.api_token = api_token or settings.hf_api_token
        self._dimension = settings.embeddings_dimension

        self.headers = {}
        if self.api_token:
            self.headers["Authorization"] = f"Bearer {self.api_token}"

        logger.info(f"🤖 Embeddings: {self.model_id} (HuggingFace Inference API)")

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_text(self, text: str) -> list[float]:
        """Génère l'embedding d'un texte via l'API HuggingFace."""
        url = f"{self.API_URL}{self.model_id}"

        payload = {"inputs": text, "options": {"wait_for_model": True}}

        try:
            response = requests.post(url, headers=self.headers, json=payload, timeout=30)
            response.raise_for_status()
            result = response.json()

            # L'API retourne soit un vecteur, soit une liste de vecteurs par token
            # Pour sentence-transformers, c'est généralement un vecteur unique
            if isinstance(result, list) and len(result) > 0:
                if isinstance(result[0], list):
                    # Moyenne des embeddings de tokens
                    import numpy as np
                    return list(np.mean(result, axis=0))
                return result

            raise ValueError(f"Unexpected response format: {type(result)}")

        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Erreur API HuggingFace: {e}")
            raise

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Génère les embeddings de plusieurs textes."""
        # L'API gratuite ne supporte pas bien le batching, on fait un par un
        embeddings = []
        for text in texts:
            embedding = self.embed_text(text)
            embeddings.append(embedding)
        return embeddings


class MockEmbeddings(EmbeddingProvider):
    """
    Embeddings factices pour les tests sans connexion.
    Génère des vecteurs aléatoires déterministes basés sur le hash du texte.
    """

    def __init__(self, dimension: int | None = None):
        self._dimension = dimension or settings.embeddings_dimension
        logger.warning("⚠️  Utilisation de MockEmbeddings (pas pour production!)")

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_text(self, text: str) -> list[float]:
        """Génère un embedding factice basé sur le hash du texte."""
        import hashlib
        import struct

        # Hash le texte
        hash_bytes = hashlib.sha256(text.encode()).digest()

        # Générer des floats à partir du hash
        embedding = []
        for i in range(0, min(len(hash_bytes), self._dimension * 4), 4):
            if len(embedding) >= self._dimension:
                break
            value = struct.unpack('f', hash_bytes[i:i+4])[0]
            # Normaliser entre -1 et 1
            normalized = (value % 2) - 1
            embedding.append(normalized)

        # Compléter si nécessaire
        import random
        random.seed(hash(text))
        while len(embedding) < self._dimension:
            embedding.append(random.uniform(-1, 1))

        return embedding[:self._dimension]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_text(text) for text in texts]


def get_embeddings_provider(use_mock: bool = False) -> EmbeddingProvider:
    """
    Factory pour obtenir un provider d'embeddings.

    Args:
        use_mock: Si True, utilise le provider Mock pour les tests

    Returns:
        Instance d'EmbeddingProvider
    """
    if use_mock:
        return MockEmbeddings()

    return HuggingFaceInferenceEmbeddings()


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test embeddings")
    parser.add_argument("--text", type=str, default="Paracétamol 1000mg", help="Text to embed")
    parser.add_argument("--mock", action="store_true", help="Use mock embeddings")
    args = parser.parse_args()

    provider = get_embeddings_provider(use_mock=args.mock)

    print(f"📝 Texte: {args.text}")
    print(f"🤖 Provider: {type(provider).__name__}")
    print(f"📐 Dimension: {provider.dimension}")

    embedding = provider.embed_text(args.text)
    print(f"✅ Embedding généré: {len(embedding)} dimensions")
    print(f"   Premiers éléments: {embedding[:5]}")
