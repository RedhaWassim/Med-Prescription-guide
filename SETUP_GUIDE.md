# 🚀 Guide d'Installation Complet - Techia GraphRAG

## Prérequis à installer

### 1. Python 3.11+
Télécharge et installe Python 3.11 ou supérieur :
- **Windows** : https://www.python.org/downloads/
- ✅ Coche "Add Python to PATH" pendant l'installation

Vérifie :
```bash
python --version
# Doit afficher Python 3.11.x ou supérieur
```

### 2. Poetry (gestionnaire de dépendances Python)
```bash
pip install poetry
```

Vérifie :
```bash
poetry --version
```

### 3. Docker Desktop
Télécharge et installe Docker Desktop :
- **Windows** : https://www.docker.com/products/docker-desktop/
- Après installation, lance Docker Desktop et attends qu'il démarre

Vérifie :
```bash
docker --version
docker-compose --version
```

### 4. (Optionnel) Ollama pour le LLM local
Télécharge Ollama :
- **Windows** : https://ollama.com/download

Après installation :
```bash
# Télécharger un modèle (Mistral recommandé, ~4 Go)
ollama pull mistral
```

---

## Étape 1 : Configuration du projet

```bash
# Aller dans le dossier du projet
cd d:\projects\techia

# Copier la configuration
copy .env.example .env

# Installer les dépendances Python
poetry install
```

⏱️ **Durée** : ~2-5 minutes (téléchargement des packages)

---

## Étape 2 : Lancer les services Docker

```bash
# Démarrer MinIO, Neo4j, Qdrant
docker-compose up -d

# Vérifier que tout est lancé
docker-compose ps
```

⏱️ **Durée** : ~1-3 minutes (téléchargement des images Docker la première fois)

**Vérifier les services** :
- MinIO Console : http://localhost:9001 (login: minioadmin / minioadmin)
- Neo4j Browser : http://localhost:7474 (login: neo4j / password123)
- Qdrant Dashboard : http://localhost:6333/dashboard

---

## Étape 3 : Initialiser les buckets MinIO

```bash
poetry run python -m src.ingestion.minio_client --init
```

Tu devrais voir :
```
🪣 Initializing MinIO buckets...
✅ Bucket 'bronze' créé
✅ Bucket 'silver' créé
✅ Bucket 'gold' créé
✅ Bucket 'documents' créé
```

---

## Étape 4 : Extraire un échantillon des données

Ton fichier `medicsearch.medicines.json` fait 1.8 Go. On extrait d'abord un échantillon :

```bash
# Extraire 100 médicaments pour les tests (rapide)
poetry run python -m src.ingestion.extract_sample --count 100
```

Tu devrais voir :
```
📊 Extraction de 100 médicaments depuis ...
✅ 100 médicaments extraits
💾 Échantillon sauvegardé: data\sample\medications_sample.json
```

---

## Étape 5 : Transformer les données (Pipeline Medallion)

### 5.1 Bronze → Silver
```bash
poetry run python -m src.medallion.bronze_to_silver
```

Résultat attendu :
```
📥 Lecture des données Bronze: data\sample\medications_sample.json
🔄 Transformation Bronze → Silver...
✅ Écrit: data\silver\silver_medicament.parquet
✅ Écrit: data\silver\silver_rcp_section.parquet
```

### 5.2 Silver → Gold
```bash
poetry run python -m src.medallion.silver_to_gold
```

Résultat attendu :
```
🔄 Création de gold_drug_knowledge...
✅ Écrit: data\gold\gold_drug_knowledge.parquet
✅ Écrit: data\gold\gold_drug_for_graph.parquet
✅ Écrit: data\gold\gold_rcp_chunks.parquet
```

---

## Étape 6 : Construire le graphe Neo4j

```bash
poetry run python -m src.graph.build_graph_from_gold
```

Résultat attendu :
```
📥 Lecture des données Gold...
✅ Connexion Neo4j établie
🔄 Construction du graphe...
📊 Statistiques du graphe créé:
   - drugs_created: 100
   - conditions_created: X
   - treats_relations: X
```

**Vérifier dans Neo4j Browser** (http://localhost:7474) :
```cypher
MATCH (n) RETURN n LIMIT 25
```

---

## Étape 7 : Indexer dans Qdrant (Vector Store)

```bash
# Utilise --mock pour les embeddings sans connexion HuggingFace
poetry run python -m src.vectorstore.index_gold_docs --mock
```

Résultat attendu :
```
📥 Lecture des chunks RCP...
✅ Collection 'medications_rcp' créée
📊 Statistiques d'indexation:
   - chunks_indexed: X
   - drugs_indexed: X
```

---

## Étape 8 : Lancer l'API

```bash
poetry run uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
```

L'API démarre sur http://localhost:8000

**Ouvrir Swagger UI** : http://localhost:8000/docs

---

## Étape 9 : Tester l'API

### 9.1 Health Check
```bash
curl http://localhost:8000/health
```

### 9.2 Aide à la prescription
Dans PowerShell :
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/prescription" `
  -Method Post `
  -ContentType "application/json" `
  -Body '{"diagnosis": "hypertension", "age": 65, "allergies": ["Pénicilline"]}'
```

Ou avec curl :
```bash
curl -X POST http://localhost:8000/api/v1/prescription ^
  -H "Content-Type: application/json" ^
  -d "{\"diagnosis\": \"hypertension\", \"age\": 65}"
```

---

## Étape 10 : Lancer les tests unitaires

```bash
poetry run pytest -v
```

---

## ✅ Récapitulatif des commandes

```bash
# Setup initial
cd d:\projects\techia
copy .env.example .env
poetry install
docker-compose up -d

# Pipeline de données
poetry run python -m src.ingestion.minio_client --init
poetry run python -m src.ingestion.extract_sample --count 100
poetry run python -m src.medallion.bronze_to_silver
poetry run python -m src.medallion.silver_to_gold
poetry run python -m src.graph.build_graph_from_gold
poetry run python -m src.vectorstore.index_gold_docs --mock

# Lancer l'API
poetry run uvicorn src.api.main:app --reload

# Tests
poetry run pytest -v
```

---

## 🔧 Problèmes courants

### Docker ne démarre pas
- Vérifie que Docker Desktop est lancé
- Sur Windows, active WSL2 si demandé

### Erreur "Module not found"
```bash
poetry install  # Réinstaller les dépendances
```

### Neo4j connection refused
- Attends ~30 secondes après `docker-compose up`
- Vérifie : `docker-compose logs neo4j`

### Port déjà utilisé
```bash
# Changer le port de l'API
poetry run uvicorn src.api.main:app --port 8001
```

---

## 📊 URLs des services

| Service | URL |
|---------|-----|
| **FastAPI Docs** | http://localhost:8000/docs |
| **MinIO Console** | http://localhost:9001 |
| **Neo4j Browser** | http://localhost:7474 |
| **Qdrant Dashboard** | http://localhost:6333/dashboard |
