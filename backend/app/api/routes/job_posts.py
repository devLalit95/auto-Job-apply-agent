from __future__ import annotations

import hashlib
import io
import re
import warnings
from datetime import datetime
from typing import Annotated, cast
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx
import pytesseract  # type: ignore[import-untyped]
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field
from pypdf import PdfReader
from pytesseract import TesseractNotFoundError

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.api.supabase import (
    delete_storage_object,
    rest_headers,
    supabase_url,
)
from app.core.config import settings

router = APIRouter(prefix="/job-posts", tags=["job-posts"])
current_user = Depends(get_current_user)
PARSER_VERSION = "job-post-extractor/1"
MAX_TEXT_LENGTH = 100_000
MAX_IMAGE_PIXELS = 25_000_000
IMAGE_MIME_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
}


class JobPostTextInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=10, max_length=MAX_TEXT_LENGTH)


class JobPost(BaseModel):
    id: UUID
    input_type: str
    original_text: str
    extracted_text: str | None
    content_sha256: str
    extraction_status: str
    parser_version: str | None
    created_at: datetime


class JobPostDownload(BaseModel):
    signed_url: str


async def _read_limited(upload: UploadFile) -> bytes:
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    chunks: list[bytes] = []
    size = 0
    while chunk := await upload.read(1024 * 1024):
        size += len(chunk)
        if size > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"File exceeds the {settings.max_upload_size_mb} MB limit",
            )
        chunks.append(chunk)
    if not size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Uploaded file is empty",
        )
    return b"".join(chunks)


def _extract_pdf(content: bytes) -> str:
    if not content.startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The uploaded file is not a valid PDF",
        )
    try:
        reader = PdfReader(io.BytesIO(content), strict=True)
        if reader.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Password-protected PDFs are not supported",
            )
        if len(reader.pages) > settings.max_pdf_pages:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"PDF exceeds the {settings.max_pdf_pages} page limit",
            )
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Unable to extract text from the PDF",
        ) from exc
    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="PDF contains no selectable text; paste the job post text instead",
        )
    return text


def _extract_image(content: bytes) -> tuple[str, str]:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(content)) as source:
                image_type = source.format
                if image_type not in IMAGE_MIME_TYPES:
                    raise HTTPException(
                        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                        detail="Supported image formats are PNG and JPEG",
                    )
                if source.width * source.height > MAX_IMAGE_PIXELS:
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail="Image dimensions exceed the supported limit",
                    )
                image = ImageOps.exif_transpose(source).convert("RGB")
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="The uploaded file is not a valid PNG or JPEG image",
        ) from exc
    except Image.DecompressionBombWarning as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Image dimensions exceed the supported limit",
        ) from exc

    try:
        text = pytesseract.image_to_string(image, lang="eng", timeout=20).strip()
    except TesseractNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local OCR is unavailable; install the Tesseract OCR engine",
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Image text extraction timed out",
        ) from exc
    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No readable text was found in the image",
        )
    return IMAGE_MIME_TYPES[image_type], text


def _safe_filename(filename: str) -> str:
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
    if not name or len(name) > 255:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Filename must be between 1 and 255 characters",
        )
    return name


def _row_id(user_id: str, post_id: UUID, filename: str) -> str:
    return f"{user_id}/{post_id}/{filename}"


def _insert_headers(user: AuthenticatedUser) -> dict[str, str]:
    return rest_headers(user) | {"Prefer": "return=representation"}


def _parse_insert_response(response: httpx.Response) -> dict[str, object]:
    if response.status_code not in (200, 201):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to save job post",
        )
    rows = response.json()
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid saved job post response",
        )
    return cast(dict[str, object], rows[0])


@router.post("", response_model=JobPost, status_code=status.HTTP_201_CREATED)
async def create_text_job_post(
    payload: JobPostTextInput,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    text = payload.text.strip()
    if len(text) < 10:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Job post text must contain at least 10 non-whitespace characters",
        )
    body = {
        "id": str(uuid4()),
        "user_id": user.id,
        "input_type": "TEXT",
        "original_text": text,
        "extracted_text": text,
        "content_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "extraction_status": "READY",
        "parser_version": PARSER_VERSION,
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                supabase_url("/rest/v1/job_posts"),
                headers=_insert_headers(user),
                json=body,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job-post service unavailable",
        ) from exc
    return _parse_insert_response(response)


@router.post(
    "/upload",
    response_model=JobPost,
    status_code=status.HTTP_201_CREATED,
)
async def upload_job_post(
    file: Annotated[UploadFile, File()],
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    content = await _read_limited(file)
    filename = _safe_filename(file.filename or "")
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if extension == "pdf":
        input_type = "PDF"
        mime_type = "application/pdf"
        extracted_text = _extract_pdf(content)
    elif extension in ("png", "jpg", "jpeg"):
        input_type = "IMAGE"
        mime_type, extracted_text = _extract_image(content)
    else:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Supported job-post uploads are PDF, PNG, and JPEG",
        )

    post_id = uuid4()
    storage_path = _row_id(user.id, post_id, filename)
    body = {
        "id": str(post_id),
        "user_id": user.id,
        "input_type": input_type,
        "storage_path": storage_path,
        "original_text": extracted_text,
        "extracted_text": extracted_text,
        "content_sha256": hashlib.sha256(content).hexdigest(),
        "extraction_status": "READY",
        "parser_version": PARSER_VERSION,
    }
    encoded_path = quote(storage_path, safe="/")
    stored = False

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            storage_response = await client.post(
                supabase_url(f"/storage/v1/object/job-posts/{encoded_path}"),
                content=content,
                headers=rest_headers(user)
                | {"Content-Type": mime_type, "x-upsert": "false"},
            )
            if storage_response.status_code not in (200, 201):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to store uploaded job post",
                )
            stored = True
            inserted = await client.post(
                supabase_url("/rest/v1/job_posts"),
                headers=_insert_headers(user),
                json=body,
            )
            try:
                row = _parse_insert_response(inserted)
            except HTTPException:
                await delete_storage_object(client, user, "job-posts", storage_path)
                raise
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        if stored:
            async with httpx.AsyncClient(timeout=20.0) as cleanup_client:
                await delete_storage_object(
                    cleanup_client, user, "job-posts", storage_path
                )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job-post service unavailable",
        ) from exc
    return row


@router.get("", response_model=list[JobPost])
async def list_job_posts(
    user: AuthenticatedUser = current_user,
) -> list[dict[str, object]]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                supabase_url("/rest/v1/job_posts"),
                params={
                    "select": (
                        "id,input_type,original_text,extracted_text,content_sha256,"
                        "extraction_status,parser_version,created_at"
                    ),
                    "order": "created_at.desc",
                },
                headers=rest_headers(user),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job-post service unavailable",
        ) from exc
    if response.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve job posts",
        )
    rows = response.json()
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid job-post list response",
        )
    return cast(list[dict[str, object]], rows)


@router.get("/{post_id}/download", response_model=JobPostDownload)
async def download_job_post(
    post_id: UUID,
    user: AuthenticatedUser = current_user,
) -> dict[str, str]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                supabase_url("/rest/v1/job_posts"),
                params={
                    "select": "storage_path",
                    "id": f"eq.{post_id}",
                    "limit": "1",
                },
                headers=rest_headers(user),
            )
            if response.status_code != status.HTTP_200_OK:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to retrieve job post",
                )
            rows = response.json()
            if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Job-post file not found",
                )
            storage_path = rows[0].get("storage_path")
            if not isinstance(storage_path, str):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Job post has no uploaded file",
                )
            signed = await client.post(
                supabase_url(
                    f"/storage/v1/object/sign/job-posts/{quote(storage_path, safe='/')}"
                ),
                headers=rest_headers(user),
                json={"expiresIn": 300},
            )
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job-post service unavailable",
        ) from exc

    if signed.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to create job-post download link",
        )
    signed_path = signed.json().get("signedURL")
    if not isinstance(signed_path, str):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid signed download response",
        )
    if signed_path.startswith("http"):
        signed_url = signed_path
    elif signed_path.startswith("/storage/v1/"):
        signed_url = supabase_url(signed_path)
    else:
        signed_url = supabase_url(f"/storage/v1/{signed_path.lstrip('/')}")
    return {"signed_url": signed_url}
