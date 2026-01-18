from src.medallion.duckdb_utils import get_duckdb_connection, read_parquet_from_minio
from src.config import settings

if __name__ == "__main__":
    with get_duckdb_connection(with_s3=True) as conn:
        rel = read_parquet_from_minio(
            conn,
            settings.bucket_silver,           # "silver"
            "silver_medicament.parquet",
        )
        # afficher 5 lignes
        df = rel.limit(5).to_df()
        print(df[["id", "title", "substances_actives", "indications"]])
