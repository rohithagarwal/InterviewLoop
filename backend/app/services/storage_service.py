import uuid
from pathlib import Path
from typing import Tuple

from app.core.config import settings

ALLOWED_AUDIO_MIME_TYPES = {
    "audio/webm",
    "audio/ogg",
    "audio/wav",
    "audio/x-wav",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "video/webm",
}
ALLOWED_EXTENSIONS = {".webm", ".ogg", ".wav", ".mp3", ".mp4", ".m4a"}
MAX_RECORDING_BYTES = 25 * 1024 * 1024  # 25 MB


class StorageService:
    """Local-first recording storage abstraction (extensible to S3/R2 object storage)."""

    def __init__(self, base_dir: str | None = None) -> None:
        self.base_path = Path(base_dir or settings.recordings_dir).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def save_audio(self, session_id: int, filename: str, mime_type: str, content: bytes) -> Tuple[str, int]:
        if not content:
            raise ValueError("Uploaded audio file is empty.")
        if len(content) > MAX_RECORDING_BYTES:
            raise ValueError("Recording exceeds 25 MB upload limit.")

        ext = Path(filename).suffix.lower() or ".webm"
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported audio extension '{ext}'.")
        clean_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
        if clean_mime not in ALLOWED_AUDIO_MIME_TYPES:
            raise ValueError(f"Unsupported audio MIME type '{clean_mime}'.")

        # Block disguised executable, script, archive, or document signatures
        disallowed_prefixes = (b"MZ", b"\x7fELF", b"#!/", b"<html", b"<script", b"<?php", b"%PDF", b"PK\x03\x04")
        if any(content.lstrip().startswith(sig) for sig in disallowed_prefixes):
            raise ValueError("Uploaded file signature does not match an allowed audio format.")

        storage_key = f"session_{session_id}/{uuid.uuid4().hex}{ext}"
        if settings.storage_backend.lower() == "r2" and settings.r2_endpoint_url and settings.r2_bucket_name:
            client = self._r2_client()
            client.put_object(
                Bucket=settings.r2_bucket_name,
                Key=storage_key,
                Body=content,
                ContentType=clean_mime,
            )
            return storage_key, len(content)

        target = (self.base_path / storage_key).resolve()
        if not str(target).startswith(str(self.base_path)):
            raise ValueError("Invalid storage path.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return storage_key, len(content)

    def _r2_client(self):
        import boto3
        return boto3.client(
            "s3",
            endpoint_url=settings.r2_endpoint_url,
            aws_access_key_id=settings.r2_access_key_id,
            aws_secret_access_key=settings.r2_secret_access_key,
            region_name="auto",
        )

    def generate_presigned_url(self, storage_key: str, expires_seconds: int = 300) -> str:
        if settings.storage_backend.lower() != "r2":
            raise ValueError("Presigned URLs are only available when STORAGE_BACKEND=r2.")
        return self._r2_client().generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.r2_bucket_name, "Key": storage_key},
            ExpiresIn=expires_seconds,
        )

    def resolve_path(self, storage_key: str) -> Path:
        target = (self.base_path / storage_key).resolve()
        if not str(target).startswith(str(self.base_path)):
            raise ValueError("Invalid storage path.")
        return target

    def delete_audio(self, storage_key: str) -> bool:
        if settings.storage_backend.lower() == "r2" and settings.r2_endpoint_url and settings.r2_bucket_name:
            self._r2_client().delete_object(Bucket=settings.r2_bucket_name, Key=storage_key)
            return True
        target = self.resolve_path(storage_key)
        if target.exists() and target.is_file():
            target.unlink()
            return True
        return False


storage_service = StorageService()
