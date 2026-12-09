import logging
import os
from pathlib import Path
import tempfile
import re
from uuid import uuid4

from fastapi import HTTPException, Request

from app.core.config import settings
from app.services.media_access import sign_upload_token

try:
    import boto3
except ImportError:  # pragma: no cover - dependency installed in runtime.
    boto3 = None


logger = logging.getLogger("framenote.storage")


def _can_use_r2() -> bool:
    return bool(
        settings.r2_endpoint
        and settings.r2_access_key_id
        and settings.r2_secret_access_key
        and settings.r2_bucket
        and boto3 is not None
    )


def build_object_key(file_name: str, user_id: str) -> str:
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file_name).name.strip())[:120] or "upload.bin"
    return f"uploads/{user_id}/{uuid4()}-{safe_name}"


def create_upload_presign(object_key: str, content_type: str, fallback_base_url: str, user_id: str) -> tuple[str, str, dict[str, str], dict[str, str], int]:
    expires = 900
    headers = {"Content-Type": content_type}

    if _can_use_r2():
        signed_url = _r2_client().generate_presigned_url(
            "put_object",
            Params={
                "Bucket": settings.r2_bucket,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=expires,
        )
        return signed_url, "PUT", headers, {}, expires

    # Local fallback for immediate development without cloud storage credentials.
    token = sign_upload_token(user_id, object_key)
    upload_url = f"{fallback_base_url.rstrip('/')}{settings.api_v1_prefix}/uploads/mock/{object_key}?upload_token={token}"
    return upload_url, "PUT", headers, {}, expires


async def save_mock_upload(object_key: str, request: Request) -> Path:
    if not object_key.startswith("uploads/"):
        raise HTTPException(status_code=400, detail="Invalid object key")

    root = Path(settings.local_upload_dir).resolve()
    destination = (root / object_key).resolve()
    if root not in destination.parents:
        raise HTTPException(status_code=400, detail="Invalid object key")
    destination.parent.mkdir(parents=True, exist_ok=True)
    size = 0
    try:
        with destination.open("xb") as handle:
            async for chunk in request.stream():
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise HTTPException(status_code=413, detail="Upload is too large")
                handle.write(chunk)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail="Upload link has already been used") from exc
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return destination


def _r2_client():
    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name="auto",
    )


def _local_upload_path(object_key: str) -> Path:
    if not object_key.startswith("uploads/"):
        raise HTTPException(status_code=400, detail="Invalid object key")

    root = Path(settings.local_upload_dir)
    local_path = (root / object_key).resolve()
    if root.resolve() not in local_path.parents and local_path != root.resolve():
        raise HTTPException(status_code=400, detail="Invalid object key")
    return local_path


def presigned_upload_download_url(object_key: str, expires_seconds: int = 600) -> str | None:
    """A short-lived R2 GET link for streaming an upload, or None when it is served from local disk.

    R2 answers Range requests itself, so the API never proxies or buffers the video.
    """
    if _local_upload_path(object_key).exists() or not _can_use_r2():
        return None
    return _r2_client().generate_presigned_url(
        "get_object", Params={"Bucket": settings.r2_bucket, "Key": object_key}, ExpiresIn=expires_seconds
    )


def uploaded_object_size(object_key: str) -> int | None:
    """Size in bytes of an uploaded file, from local disk or R2 (HEAD request, no download). None if unknown."""
    try:
        local_path = _local_upload_path(object_key)
    except HTTPException:
        return None
    if local_path.is_file():
        return local_path.stat().st_size
    if not _can_use_r2():
        return None
    try:
        head = _r2_client().head_object(Bucket=settings.r2_bucket, Key=object_key)
        return int(head.get("ContentLength") or 0)
    except Exception as exc:
        status = getattr(exc, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
        code = getattr(exc, "response", {}).get("Error", {}).get("Code")
        if status == 404 or code in {"404", "NoSuchKey", "NotFound"}:
            return 0  # the file is gone, so it takes no space; cached so it isn't checked again
        # R2 unreachable or credentials failing: unknown for now, measured again next time.
        return None


def delete_uploaded_object(object_key: str) -> bool:
    """Delete an uploaded file from local disk and R2. True if it is gone (or was never there)."""
    try:
        local_path = _local_upload_path(object_key)
    except HTTPException:
        return False
    if local_path.is_file():
        local_path.unlink()
    if not _can_use_r2():
        return True
    try:
        # S3/R2 delete is idempotent: deleting a missing key succeeds.
        _r2_client().delete_object(Bucket=settings.r2_bucket, Key=object_key)
        return True
    except Exception:
        return False


def resolve_uploaded_object_path(object_key: str) -> Path:
    """Local path of an upload for the worker pipeline, downloading it from R2 when needed."""
    local_path = _local_upload_path(object_key)
    if local_path.exists():
        return local_path

    if _can_use_r2():
        target_dir = Path(tempfile.gettempdir()) / "framenote-r2-cache"
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / object_key.replace("/", "_")
        if target_path.exists():
            return target_path
        # Download under a unique name and rename, so concurrent jobs never read a half-written file.
        partial_path = target_dir / f"{target_path.name}.{uuid4().hex}.part"
        try:
            _r2_client().download_file(settings.r2_bucket, object_key, str(partial_path))
            os.replace(partial_path, target_path)
        finally:
            partial_path.unlink(missing_ok=True)
        return target_path

    raise HTTPException(status_code=404, detail="Uploaded media not found")


def build_processed_asset_path(asset_key: str) -> Path:
    if not asset_key.startswith("frames/"):
        raise HTTPException(status_code=400, detail="Invalid asset key")

    root = Path(settings.local_processed_dir)
    path = root / asset_key
    resolved = path.resolve()
    if root.resolve() not in resolved.parents and resolved != root.resolve():
        raise HTTPException(status_code=400, detail="Invalid asset path")
    return resolved


_ASSET_CONTENT_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".pdf": "application/pdf"}


def persist_processed_asset(asset_key: str) -> None:
    """Copy a frame or PDF the current process just wrote to R2.

    In production the API and the Celery worker run on separate machines with separate disks, so a
    file only on the worker's disk would be invisible to the API (and the other way round). No-op
    without R2, where both processes share the local disk.
    """
    if not _can_use_r2():
        return
    path = build_processed_asset_path(asset_key)
    content_type = _ASSET_CONTENT_TYPES.get(path.suffix.lower(), "application/octet-stream")
    try:
        _r2_client().upload_file(str(path), settings.r2_bucket, asset_key, ExtraArgs={"ContentType": content_type})
    except Exception:
        # The local copy still works on this machine; failing the whole job over a copy would lose the analysis.
        logger.exception("Could not copy %s to R2; it will only be served by this machine", asset_key)


def presigned_processed_asset_url(
    asset_key: str, expires_seconds: int = 600, content_disposition: str | None = None
) -> str | None:
    """A short-lived R2 GET link for a frame/PDF this machine doesn't have locally, else None.

    content_disposition (e.g. 'attachment; filename="x.pdf"') makes R2 send that header, so the
    browser saves the file instead of opening it.
    """
    if build_processed_asset_path(asset_key).is_file() or not _can_use_r2():
        return None
    params = {"Bucket": settings.r2_bucket, "Key": asset_key}
    if content_disposition:
        params["ResponseContentDisposition"] = content_disposition
    return _r2_client().generate_presigned_url("get_object", Params=params, ExpiresIn=expires_seconds)


def resolve_processed_asset_path(asset_key: str) -> Path:
    """Local path of a frame/PDF, downloading it from R2 when another machine produced it."""
    path = build_processed_asset_path(asset_key)
    if path.is_file():
        return path
    if _can_use_r2():
        path.parent.mkdir(parents=True, exist_ok=True)
        partial_path = path.with_name(f"{path.name}.{uuid4().hex}.part")
        try:
            _r2_client().download_file(settings.r2_bucket, asset_key, str(partial_path))
            os.replace(partial_path, path)
            return path
        except Exception as exc:
            raise HTTPException(status_code=404, detail="Asset not found") from exc
        finally:
            partial_path.unlink(missing_ok=True)
    raise HTTPException(status_code=404, detail="Asset not found")
