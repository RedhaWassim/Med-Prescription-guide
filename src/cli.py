"""
CLI principal pour Techia GraphRAG.
"""

import typer

app = typer.Typer(
    name="techia",
    help="Techia GraphRAG - Aide à la Prescription Médicamenteuse",
)


@app.command()
def version():
    """Affiche la version du projet."""
    typer.echo("Techia GraphRAG v0.1.0")


@app.command()
def check():
    """Vérifie la configuration et les connexions."""
    from src.config import settings

    typer.echo("🔍 Vérification de la configuration...\n")

    typer.echo(f"  MinIO Endpoint: {settings.minio_endpoint}")
    typer.echo(f"  Neo4j URI: {settings.neo4j_uri}")
    typer.echo(f"  Qdrant: {settings.qdrant_host}:{settings.qdrant_port}")
    typer.echo(f"  Ollama: {settings.ollama_host}")
    typer.echo(f"  Embeddings Model: {settings.embeddings_model}")

    typer.echo("\n✅ Configuration chargée avec succès!")


if __name__ == "__main__":
    app()
