"""
Utilitaires DuckDB pour l'architecture Medallion.
Gère la connexion, les extensions S3, et les opérations Parquet.
"""

from contextlib import contextmanager
from pathlib import Path
from typing import Generator

import duckdb
from loguru import logger

from src.config import settings


def get_s3_config_sql() -> str:
    """Retourne le SQL pour configurer l'accès S3/MinIO."""
    return f"""
    SET s3_endpoint = '{settings.minio_endpoint}';
    SET s3_access_key_id = '{settings.minio_root_user}';
    SET s3_secret_access_key = '{settings.minio_root_password}';
    SET s3_use_ssl = {'true' if settings.minio_secure else 'false'};
    SET s3_url_style = 'path';
    """


@contextmanager
def get_duckdb_connection(
    database: str | Path = ":memory:",
    with_s3: bool = False,
) -> Generator[duckdb.DuckDBPyConnection, None, None]:
    """
    Context manager pour obtenir une connexion DuckDB.

    Args:
        database: Chemin vers la base de données (default: in-memory)
        with_s3: Si True, configure l'accès S3/MinIO

    Yields:
        Connexion DuckDB
    """
    conn = duckdb.connect(str(database))

    try:
        # Installer et charger les extensions nécessaires
        conn.execute("INSTALL httpfs;")
        conn.execute("LOAD httpfs;")
        conn.execute("INSTALL json;")
        conn.execute("LOAD json;")

        if with_s3:
            conn.execute(get_s3_config_sql())
            logger.debug("✅ DuckDB S3/MinIO configuré")

        yield conn

    finally:
        conn.close()


def read_json_from_minio(
    conn: duckdb.DuckDBPyConnection,
    bucket: str,
    object_name: str,
) -> duckdb.DuckDBPyRelation:
    """
    Lit un fichier JSON depuis MinIO dans DuckDB.

    Args:
        conn: Connexion DuckDB
        bucket: Nom du bucket
        object_name: Chemin de l'objet

    Returns:
        Relation DuckDB
    """
    s3_path = f"s3://{bucket}/{object_name}"
    return conn.read_json(s3_path)


def write_parquet_to_minio(
    conn: duckdb.DuckDBPyConnection,
    query_or_table: str,
    bucket: str,
    object_name: str,
) -> None:
    """
    Écrit le résultat d'une requête en Parquet vers MinIO.

    Args:
        conn: Connexion DuckDB
        query_or_table: Requête SQL ou nom de table
        bucket: Nom du bucket destination
        object_name: Chemin de l'objet (doit finir par .parquet)
    """
    s3_path = f"s3://{bucket}/{object_name}"

    # Déterminer si c'est une table ou une requête
    if " " in query_or_table:
        sql = f"COPY ({query_or_table}) TO '{s3_path}' (FORMAT PARQUET);"
    else:
        sql = f"COPY {query_or_table} TO '{s3_path}' (FORMAT PARQUET);"

    conn.execute(sql)
    logger.info(f"✅ Parquet écrit: {s3_path}")


def read_parquet_from_minio(
    conn: duckdb.DuckDBPyConnection,
    bucket: str,
    object_name: str,
) -> duckdb.DuckDBPyRelation:
    """
    Lit un fichier Parquet depuis MinIO.

    Args:
        conn: Connexion DuckDB
        bucket: Nom du bucket
        object_name: Chemin de l'objet

    Returns:
        Relation DuckDB
    """
    s3_path = f"s3://{bucket}/{object_name}"
    return conn.read_parquet(s3_path)


def read_parquet_glob_from_minio(
    conn: duckdb.DuckDBPyConnection,
    bucket: str,
    pattern: str,
) -> duckdb.DuckDBPyRelation:
    """
    Lit plusieurs fichiers Parquet avec un pattern glob.

    Args:
        conn: Connexion DuckDB
        bucket: Nom du bucket
        pattern: Pattern glob (ex: "silver/*.parquet")

    Returns:
        Relation DuckDB
    """
    s3_path = f"s3://{bucket}/{pattern}"
    return conn.read_parquet(s3_path)


def query_to_dataframe(conn: duckdb.DuckDBPyConnection, sql: str):
    """Exécute une requête et retourne un DataFrame pandas."""
    return conn.execute(sql).fetchdf()


def table_exists(conn: duckdb.DuckDBPyConnection, table_name: str) -> bool:
    """Vérifie si une table existe."""
    try:
        conn.execute(f"SELECT 1 FROM {table_name} LIMIT 1")
        return True
    except duckdb.CatalogException:
        return False


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("🦆 Test DuckDB connection...")

    with get_duckdb_connection(with_s3=False) as conn:
        result = conn.execute("SELECT 'DuckDB is working!' AS message").fetchone()
        print(f"   {result[0]}")

    print("\n✅ DuckDB utilities ready!")
