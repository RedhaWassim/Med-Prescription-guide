"""
Interface abstraite pour les LLMs.
Supporte Ollama (local) et peut être étendu pour d'autres providers.
"""

from abc import ABC, abstractmethod
from typing import Any

import requests
from loguru import logger

from src.config import settings


class LLMInterface(ABC):
    """Interface abstraite pour les Large Language Models."""

    @abstractmethod
    def generate(self, prompt: str, context: str | None = None) -> str:
        """
        Génère une réponse à partir d'un prompt.

        Args:
            prompt: Le prompt utilisateur
            context: Contexte supplémentaire (documents RAG, etc.)

        Returns:
            Réponse générée
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Vérifie si le LLM est disponible."""
        pass


class OllamaLLM(LLMInterface):
    """
    LLM local via Ollama.
    Gratuit, fonctionne sans connexion internet (après téléchargement du modèle).
    """

    def __init__(self, model: str | None = None, host: str | None = None):
        self.model = model or settings.ollama_model
        self.host = host or settings.ollama_host
        logger.info(f"🤖 LLM: Ollama ({self.model}) @ {self.host}")

    def is_available(self) -> bool:
        """Vérifie si Ollama est accessible."""
        try:
            response = requests.get(f"{self.host}/api/tags", timeout=5)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

    def generate(self, prompt: str, context: str | None = None) -> str:
        """Génère une réponse via Ollama."""
        # Construire le prompt complet
        full_prompt = prompt
        if context:
            full_prompt = f"""Contexte:
{context}

Question/Instruction:
{prompt}

Réponse:"""

        payload = {
            "model": self.model,
            "prompt": full_prompt,
            "stream": False,
        }

        try:
            response = requests.post(
                f"{self.host}/api/generate",
                json=payload,
                timeout=120,
            )
            response.raise_for_status()
            return response.json().get("response", "")

        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Erreur Ollama: {e}")
            raise


class MockLLM(LLMInterface):
    """
    LLM factice pour les tests sans connexion.
    Retourne une réponse structurée basée sur le contexte.
    """

    def __init__(self):
        logger.warning("⚠️  Utilisation de MockLLM (pas pour production!)")

    def is_available(self) -> bool:
        return True

    def generate(self, prompt: str, context: str | None = None) -> str:
        """Génère une réponse factice structurée."""
        response = """## Analyse de la demande

Basé sur le contexte fourni, voici mon analyse :

### Médicaments potentiellement appropriés

1. **[Médicament 1]** - Basé sur les indications thérapeutiques correspondant au diagnostic
2. **[Médicament 2]** - Alternative à considérer

### Points d'attention

- Vérifier les contre-indications spécifiques au patient
- Surveiller les interactions médicamenteuses potentielles
- Adapter la posologie selon la fonction rénale

### Références

Les informations proviennent des RCP des médicaments analysés.

---
*Note: Ceci est une réponse générée par un système de test.*
"""
        return response


class HuggingFaceInferenceLLM(LLMInterface):
    """
    LLM via l'API HuggingFace Inference (Serverless).
    Gratuit avec rate limiting, nécessite un modèle de chat.
    """

    API_URL = "https://api-inference.huggingface.co/models/"

    def __init__(self, model_id: str = "mistralai/Mistral-7B-Instruct-v0.2"):
        self.model_id = model_id
        self.api_token = settings.hf_api_token

        self.headers = {"Content-Type": "application/json"}
        if self.api_token:
            self.headers["Authorization"] = f"Bearer {self.api_token}"

        logger.info(f"🤖 LLM: HuggingFace Inference ({self.model_id})")

    def is_available(self) -> bool:
        """Vérifie si l'API est accessible."""
        try:
            response = requests.get(
                f"{self.API_URL}{self.model_id}",
                headers=self.headers,
                timeout=5,
            )
            return response.status_code in [200, 503]  # 503 = model loading
        except requests.exceptions.RequestException:
            return False

    def generate(self, prompt: str, context: str | None = None) -> str:
        """Génère une réponse via l'API HuggingFace."""
        full_prompt = prompt
        if context:
            full_prompt = f"[INST] Contexte:\n{context}\n\nQuestion:\n{prompt} [/INST]"
        else:
            full_prompt = f"[INST] {prompt} [/INST]"

        payload = {
            "inputs": full_prompt,
            "parameters": {
                "max_new_tokens": 1024,
                "temperature": 0.7,
                "do_sample": True,
            },
        }

        try:
            response = requests.post(
                f"{self.API_URL}{self.model_id}",
                headers=self.headers,
                json=payload,
                timeout=60,
            )
            response.raise_for_status()
            result = response.json()

            if isinstance(result, list) and len(result) > 0:
                return result[0].get("generated_text", "").replace(full_prompt, "").strip()

            return str(result)

        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Erreur HuggingFace: {e}")
            raise


def get_llm(provider: str = "ollama", use_mock: bool = False) -> LLMInterface:
    """
    Factory pour obtenir un LLM.

    Args:
        provider: "ollama", "huggingface", ou "mock"
        use_mock: Si True, utilise le MockLLM

    Returns:
        Instance de LLMInterface
    """
    if use_mock:
        return MockLLM()

    if provider == "ollama":
        llm = OllamaLLM()
        if not llm.is_available():
            logger.warning("⚠️  Ollama non disponible, utilisation de MockLLM")
            return MockLLM()
        return llm

    if provider == "huggingface":
        return HuggingFaceInferenceLLM()

    raise ValueError(f"Unknown LLM provider: {provider}")


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Test LLM interface")
    parser.add_argument("--provider", type=str, default="ollama", help="LLM provider")
    parser.add_argument("--prompt", type=str, default="Bonjour, comment vas-tu ?", help="Prompt")
    parser.add_argument("--mock", action="store_true", help="Use mock LLM")
    args = parser.parse_args()

    llm = get_llm(provider=args.provider, use_mock=args.mock)

    print(f"🤖 Provider: {type(llm).__name__}")
    print(f"✅ Disponible: {llm.is_available()}")
    print(f"\n📝 Prompt: {args.prompt}")
    print(f"\n💬 Réponse:\n{llm.generate(args.prompt)}")
