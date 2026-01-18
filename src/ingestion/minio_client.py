"""
Client MinIO pour la gestion du Data Lake S3-compatible.
Fournit des utilitaires pour upload/download de fichiers vers les buckets bronze/silver/gold.
"""

import io
import json
from pathlib import Path
from typing import Any

from loguru import logger
from minio import Minio
from minio.error import S3Error

from src.config import settings


class MinIOClient:
    """Client MinIO pour le Data Lake."""

    def __init__(self):
        self.client = Minio(
            endpoint=settings.minio_endpoint,
            access_key=settings.minio_root_user,
            secret_key=settings.minio_root_password,
            secure=settings.minio_secure,
        )
        self.buckets = [
            settings.bucket_bronze,
            settings.bucket_silver,
            settings.bucket_gold,
            settings.bucket_documents,
        ]

    def init_buckets(self) -> None:
        """Crée les buckets s'ils n'existent pas."""
        for bucket in self.buckets:
            try:
                if not self.client.bucket_exists(bucket):
                    self.client.make_bucket(bucket)
                    logger.info(f"✅ Bucket '{bucket}' créé")
                else:
                    logger.info(f"ℹ️  Bucket '{bucket}' existe déjà")
            except S3Error as e:
                logger.error(f"❌ Erreur création bucket '{bucket}': {e}")
                raise

    def upload_file(
        self,
        bucket: str,
        object_name: str,
        file_path: Path | str,
        content_type: str = "application/octet-stream",
    ) -> None:
        """Upload un fichier vers MinIO."""
        file_path = Path(file_path)
        try:
            self.client.fput_object(
                bucket_name=bucket,
                object_name=object_name,
                file_path=str(file_path),
                content_type=content_type,
            )
            logger.info(f"✅ Uploaded {file_path.name} → {bucket}/{object_name}")
        except S3Error as e:
            logger.error(f"❌ Erreur upload: {e}")
            raise

    def upload_json(self, bucket: str, object_name: str, data: Any) -> None:
        """Upload un objet JSON vers MinIO."""
        json_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.client.put_object(
            bucket_name=bucket,
            object_name=object_name,
            data=io.BytesIO(json_bytes),
            length=len(json_bytes),
            content_type="application/json",
        )
        logger.info(f"✅ Uploaded JSON → {bucket}/{object_name}")

    def upload_parquet(self, bucket: str, object_name: str, file_path: Path) -> None:
        """Upload un fichier Parquet vers MinIO."""
        self.upload_file(
            bucket=bucket,
            object_name=object_name,
            file_path=file_path,
            content_type="application/parquet",
        )

    def download_file(self, bucket: str, object_name: str, file_path: Path | str) -> None:
        """Download un fichier depuis MinIO."""
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.client.fget_object(
                bucket_name=bucket,
                object_name=object_name,
                file_path=str(file_path),
            )
            logger.info(f"✅ Downloaded {bucket}/{object_name} → {file_path}")
        except S3Error as e:
            logger.error(f"❌ Erreur download: {e}")
            raise

    def download_json(self, bucket: str, object_name: str) -> Any:
        """Download et parse un fichier JSON depuis MinIO."""
        try:
            response = self.client.get_object(bucket_name=bucket, object_name=object_name)
            data = json.loads(response.read().decode("utf-8"))
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            logger.error(f"❌ Erreur download JSON: {e}")
            raise

    def list_objects(self, bucket: str, prefix: str = "") -> list[str]:
        """Liste les objets dans un bucket."""
        objects = self.client.list_objects(bucket_name=bucket, prefix=prefix, recursive=True)
        return [obj.object_name for obj in objects]

    def object_exists(self, bucket: str, object_name: str) -> bool:
        """Vérifie si un objet existe."""
        try:
            self.client.stat_object(bucket_name=bucket, object_name=object_name)
            return True
        except S3Error:
            return False


def get_minio_client() -> MinIOClient:
    """Factory pour obtenir un client MinIO."""
    return MinIOClient()


# ═══════════════════════════════════════════════════════════════════════════
# CLI Entry Point
# ═══════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="MinIO Client CLI")
    parser.add_argument("--init", action="store_true", help="Initialize buckets")
    parser.add_argument("--list", type=str, help="List objects in bucket")
    args = parser.parse_args()

    client = get_minio_client()

    if args.init:
        print("🪣 Initializing MinIO buckets...")
        client.init_buckets()
        print("✅ Done!")

    if args.list:
        print(f"📂 Objects in '{args.list}':")
        for obj in client.list_objects(args.list):
            print(f"  - {obj}")
