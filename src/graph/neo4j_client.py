"""
Client Neo4j pour la gestion du graphe de connaissances médicamenteuses.
"""

from contextlib import contextmanager
from typing import Any, Generator

from loguru import logger
from neo4j import GraphDatabase, Driver, Session

from src.config import settings


class Neo4jClient:
    """Client Neo4j pour le graphe de médicaments."""

    def __init__(self):
        self._driver: Driver | None = None

    @property
    def driver(self) -> Driver:
        """Lazy initialization du driver Neo4j."""
        if self._driver is None:
            self._driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password),
            )
        return self._driver

    def close(self) -> None:
        """Ferme la connexion."""
        if self._driver:
            self._driver.close()
            self._driver = None

    def verify_connectivity(self) -> bool:
        """Vérifie la connexion à Neo4j."""
        try:
            self.driver.verify_connectivity()
            logger.info("✅ Connexion Neo4j établie")
            return True
        except Exception as e:
            logger.error(f"❌ Erreur connexion Neo4j: {e}")
            return False

    @contextmanager
    def session(self) -> Generator[Session, None, None]:
        """Context manager pour une session Neo4j."""
        session = self.driver.session()
        try:
            yield session
        finally:
            session.close()

    def run_query(self, query: str, parameters: dict[str, Any] | None = None) -> list[dict]:
        """Exécute une requête Cypher et retourne les résultats."""
        with self.session() as session:
            result = session.run(query, parameters or {})
            return [record.data() for record in result]

    def run_write(self, query: str, parameters: dict[str, Any] | None = None) -> None:
        """Exécute une requête d'écriture Cypher."""
        with self.session() as session:
            session.run(query, parameters or {})

    def clear_database(self) -> None:
        """Supprime tous les nœuds et relations (attention !)."""
        logger.warning("⚠️  Suppression de toutes les données Neo4j...")
        self.run_write("MATCH (n) DETACH DELETE n")
        logger.info("✅ Base de données vidée")

    def create_constraints(self) -> None:
        """Crée les contraintes d'unicité."""
        constraints = [
            ("Drug", "drug_id"),
            ("Disease", "name"),
            ("Condition", "name"),
        ]

        for label, prop in constraints:
            try:
                self.run_write(f"""
                    CREATE CONSTRAINT IF NOT EXISTS
                    FOR (n:{label})
                    REQUIRE n.{prop} IS UNIQUE
                """)
                logger.info(f"✅ Contrainte créée: {label}.{prop}")
            except Exception as e:
                logger.debug(f"Contrainte existe déjà ou erreur: {e}")

    def create_indexes(self) -> None:
        """Crée les index pour les recherches."""
        indexes = [
            ("Drug", "name"),
            ("Drug", "substances"),
            ("Disease", "name"),
            ("Condition", "name"),
        ]

        for label, prop in indexes:
            try:
                self.run_write(f"""
                    CREATE INDEX IF NOT EXISTS
                    FOR (n:{label})
                    ON (n.{prop})
                """)
                logger.info(f"✅ Index créé: {label}.{prop}")
            except Exception as e:
                logger.debug(f"Index existe déjà ou erreur: {e}")

    def get_stats(self) -> dict[str, int]:
        """Retourne les statistiques du graphe."""
        stats = {}

        # Compter les nœuds par label
        result = self.run_query("""
            CALL db.labels() YIELD label
            CALL apoc.cypher.run('MATCH (n:`' + label + '`) RETURN count(n) as count', {})
            YIELD value
            RETURN label, value.count as count
        """)

        for record in result:
            stats[f"nodes_{record['label'].lower()}"] = record["count"]

        # Compter les relations
        result = self.run_query("""
            CALL db.relationshipTypes() YIELD relationshipType as type
            CALL apoc.cypher.run('MATCH ()-[r:`' + type + '`]->() RETURN count(r) as count', {})
            YIELD value
            RETURN type, value.count as count
        """)

        for record in result:
            stats[f"rels_{record['type'].lower()}"] = record["count"]

        return stats


def get_neo4j_client() -> Neo4jClient:
    """Factory pour obtenir un client Neo4j."""
    return Neo4jClient()


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Neo4j Client CLI")
    parser.add_argument("--check", action="store_true", help="Check connectivity")
    parser.add_argument("--stats", action="store_true", help="Show graph stats")
    parser.add_argument("--clear", action="store_true", help="Clear database (DANGER!)")
    args = parser.parse_args()

    client = get_neo4j_client()

    if args.check:
        client.verify_connectivity()

    if args.stats:
        stats = client.get_stats()
        print("📊 Graph Statistics:")
        for key, value in stats.items():
            print(f"   {key}: {value}")

    if args.clear:
        confirm = input("⚠️  DANGER: Êtes-vous sûr de vouloir supprimer toutes les données ? (yes/no): ")
        if confirm.lower() == "yes":
            client.clear_database()

    client.close()
