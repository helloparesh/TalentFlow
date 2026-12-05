"""Safe local storage adapter (S3/Cloudflare R2 key-compatible layout)."""

from __future__ import annotations

import re
import secrets
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.core.config import get_settings

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx", ".txt"}


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "document.bin").name
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return cleaned[:150] or "document.bin"


async def save_upload(file: UploadFile, namespace: str) -> tuple[str, str, str, int]:
    """Persist an uploaded file under `<upload_dir>/<namespace>/` and return (orig_name, stored_path, mime, size)."""
    settings = get_settings()
    safe_name = sanitize_filename(file.filename or "upload.pdf")
    ext = Path(safe_name).suffix.lower()
    if ext and ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 10 MB maximum upload size")

    target_dir = (Path(settings.upload_dir) / namespace).resolve()
    root_dir = Path(settings.upload_dir).resolve()
    if not str(target_dir).startswith(str(root_dir)):
        raise HTTPException(status_code=400, detail="Invalid upload namespace")

    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{secrets.token_hex(8)}_{safe_name}"
    dest = target_dir / stored_name
    dest.write_bytes(content)

    mime = file.content_type or "application/octet-stream"
    return safe_name, str(dest), mime, len(content)


def resolve_stored_file(stored_path: str) -> Path:
    root_dir = Path(get_settings().upload_dir).resolve()
    resolved = Path(stored_path).resolve()
    if not str(resolved).startswith(str(root_dir)) or not resolved.exists():
        raise HTTPException(status_code=404, detail="Stored file not found")
    return resolved
