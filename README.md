# Techia GraphRAG - Aide à la Prescription Médicamenteuse

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Poetry](https://img.shields.io/badge/poetry-managed-blueviolet)](https://python-poetry.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **Projet universitaire** - Master IA / Data Engineering

Système d'**aide à la prescription médicamenteuse** utilisant une architecture **Medallion + GraphRAG**.

> ⚠️ **Avertissement** : Ce système est une aide à la décision et ne remplace pas l'expertise d'un professionnel de santé. Les recommandations doivent toujours être validées par un médecin ou pharmacien.

---

## 🎯 Objectif

À partir de données médicamenteuses (RCP scrapés de la base publique des médicaments) et de données patient, proposer une architecture complète pour l'aide à la prescription :

- ✅ **Aide à la prescription** (choix de médicaments + justification)
- ❌ **Pas de diagnostic** (hors scope)

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              SOURCES DE DONNÉES                              │
├──────────────────────────────────┬──────────────────────────────────────────┤
│  medicsearch.medicines.json      │        Données Patient (Mock)            │
│  (1.8 Go - RCP scrapés)          │                                          │
└──────────────────────────────────┴──────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           DATA LAKE (MinIO S3)                               │
├─────────────────────┬─────────────────────┬─────────────────────────────────┤
│     bronze/         │      silver/        │           gold/                 │
│   JSON bruts        │  Tables normalisées │      Vues analytiques           │
└─────────────────────┴─────────────────────┴─────────────────────────────────┘
                                      │
                          ┌───────────┴───────────┐
                          ▼                       ▼
┌─────────────────────────────────┐   ┌───────────────────────────────────────┐
│           Neo4j                 │   │              Qdrant                   │
│   Graphe de connaissances       │   │        Recherche vectorielle          │
│                                 │   │                                       │
│  (Drug)──TREATS──>(Disease)     │   │   Embeddings des sections RCP         │
│  (Drug)──CONTRAINDICATED──>     │   │   Recherche sémantique                │
│         (Condition)             │   │                                       │
└─────────────────────────────────┘   └───────────────────────────────────────┘
                          │                       │
                          └───────────┬───────────┘
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            RAG PIPELINE                                      │
│                                                                              │
│   1. Analyse du cas patient                                                  │
│   2. Recherche hybride (Vector + Graph)                                      │
│   3. Construction du contexte                                                │
│   4. Génération LLM (Ollama)                                                 │
│   5. Recommandation structurée                                               │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           FastAPI                                            │
│                     POST /api/v1/prescription                                │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 🛠️ Stack Technique

| Composant | Technologie | Rôle |
|-----------|-------------|------|
| **Langage** | Python 3.11+ | Core développement |
| **Dépendances** | Poetry | Gestion d'environnement |
| **Orchestration** | Make | Pipelines simples |
| **Data Lake** | MinIO | Stockage objet S3-compatible |
| **Entrepôt** | DuckDB | Transformations Medallion |
| **Graphe** | Neo4j Community | Relations médicaments |
| **Vecteurs** | Qdrant | Recherche sémantique |
| **Embeddings** | HuggingFace Inference API | Sans téléchargement |
| **LLM** | Ollama (local) | Génération gratuite |
| **API** | FastAPI | Endpoints REST |

---

## 🚀 Démarrage Rapide

### Prérequis

- Python 3.11+
- Docker & Docker Compose
- Poetry (`pip install poetry`)
- (Optionnel) Ollama pour le LLM local

### Installation

```bash
# Cloner le repo
git clone <repo-url>
cd techia

# Copier la configuration
cp .env.example .env

# Installer les dépendances
make install

# Lancer les services Docker
make docker-up

# Initialiser les buckets MinIO
make init-buckets
```

### Pipeline de données

```bash
# 1. Extraire un échantillon (1000 médicaments)
make sample

# 2. Charger vers MinIO
make ingest

# 3. Transformer Bronze → Silver → Gold
make bronze-to-silver
make silver-to-gold

# 4. Construire le graphe Neo4j
make build-graph

# 5. Indexer dans Qdrant
make build-vectorstore

# Ou tout en une commande:
make pipeline
```

### Lancer l'API

```bash
make run-api
# API disponible sur http://localhost:8000
# Documentation: http://localhost:8000/docs
```

---

## 📁 Structure du Projet

```
techia/
├── README.md
├── pyproject.toml          # Dépendances Poetry
├── Makefile                 # Commandes du projet
├── docker-compose.yml       # Services (MinIO, Neo4j, Qdrant)
├── .env.example             # Configuration template
│
├── data/
│   ├── sample/              # Données d'exemple
│   ├── bronze/              # Données brutes
│   ├── silver/              # Données normalisées
│   └── gold/                # Vues analytiques
│
├── infra/
│   └── neo4j/
│       ├── init.cypher      # Initialisation schéma
│       └── queries_example.cypher
│
├── src/
│   ├── config.py            # Configuration centralisée
│   ├── cli.py               # CLI Typer
│   │
│   ├── ingestion/           # Chargement données
│   │   ├── minio_client.py
│   │   ├── extract_sample.py
│   │   ├── load_scraped_json.py
│   │   └── mock_patient_data.py
│   │
│   ├── medallion/           # Transformations DuckDB
│   │   ├── duckdb_utils.py
│   │   ├── bronze_to_silver.py
│   │   └── silver_to_gold.py
│   │
│   ├── graph/               # Neo4j
│   │   ├── neo4j_client.py
│   │   └── build_graph_from_gold.py
│   │
│   ├── vectorstore/         # Qdrant + Embeddings
│   │   ├── qdrant_client.py
│   │   ├── embeddings.py
│   │   └── index_gold_docs.py
│   │
│   ├── rag/                 # Pipeline RAG
│   │   ├── llm_interface.py
│   │   ├── retriever.py
│   │   └── prescription_rag.py
│   │
│   └── api/                 # FastAPI
│       ├── main.py
│       ├── schemas.py
│       └── routes/
│           └── prescription.py
│
└── tests/
    ├── conftest.py
    ├── test_medallion.py
    ├── test_graph.py
    └── test_vectorstore.py
```

---

## 🔌 Endpoints API

### POST /api/v1/prescription

Génère une aide à la prescription pour un cas patient.

**Request:**
```json
{
  "diagnosis": "hypertension artérielle",
  "current_medications": ["Metformine 1000mg"],
  "allergies": ["Pénicilline"],
  "conditions": [],
  "lab_results": {"dfg_ml_min": 55},
  "age": 65,
  "is_pregnant": false
}
```

**Response:**
```json
{
  "success": true,
  "diagnosis": "hypertension artérielle",
  "recommended_medications": [
    {"name": "Ramipril 5mg", "substances": ["Ramipril"], "source": "graph_query"}
  ],
  "justification": "Basé sur l'analyse...",
  "warnings": ["Adapter la posologie à la fonction rénale"],
  "references": ["Ramipril - 4.1 Indications thérapeutiques"]
}
```

### GET /health

Vérifie l'état des services.

---

## 🧪 Tests

```bash
# Lancer tous les tests
make test

# Avec couverture
poetry run pytest --cov=src --cov-report=html

# Tests spécifiques
poetry run pytest tests/test_medallion.py -v
```

---

## 🔧 Développement

```bash
# Lint
make lint

# Format
make format

# Vérifier la configuration
poetry run techia check
```

---

## 📊 Services & Ports

| Service | Port | URL |
|---------|------|-----|
| **MinIO API** | 9000 | - |
| **MinIO Console** | 9001 | http://localhost:9001 |
| **Neo4j Browser** | 7474 | http://localhost:7474 |
| **Neo4j Bolt** | 7687 | bolt://localhost:7687 |
| **Qdrant HTTP** | 6333 | http://localhost:6333/dashboard |
| **FastAPI** | 8000 | http://localhost:8000/docs |

---

## 📝 Schéma des Données

### Bronze (JSON brut)
Fichier `medicsearch.medicines.json` avec les RCP complets.

### Silver (Tables normalisées - Parquet)
- `silver_medicament` : Médicaments avec métadonnées
- `silver_rcp_section` : Sections RCP découpées

### Gold (Vues analytiques - Parquet)
- `gold_drug_knowledge` : Vue dénormalisée pour la prescription
- `gold_drug_for_graph` : Format optimisé pour Neo4j
- `gold_rcp_chunks` : Chunks pour l'indexation vectorielle

---

## 🤝 Contributeurs

Projet universitaire - Master IA / Data Engineering

---

## 📄 License

MIT License - Voir [LICENSE](LICENSE)
