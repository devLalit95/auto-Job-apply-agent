from __future__ import annotations

import hashlib
import io
import re
import zipfile
from datetime import datetime
from typing import Annotated, cast
from urllib.parse import quote
from uuid import UUID, uuid4

import httpx
from docx import Document
from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from pydantic import BaseModel
from pypdf import PdfReader

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.api.routes.profiles import rest_headers
from app.core.config import settings

router = APIRouter(prefix="/resumes", tags=["resumes"])
current_user = Depends(get_current_user)
PARSER_VERSION = "resume-parser/1"
SUPPORTED_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".txt": "text/plain",
}


class Resume(BaseModel):
    id: UUID
    series_id: UUID
    original_filename: str
    mime_type: str
    file_size_bytes: int
    sha256: str
    version_number: int
    parser_version: str | None
    status: str
    is_active: bool
    created_at: datetime


class ResumeDownload(BaseModel):
    signed_url: str


def _service_url(path: str) -> str:
    if not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )
    return f"{settings.supabase_url.rstrip('/')}{path}"


def _storage_path(user_id: str, series_id: UUID, resume_id: UUID, filename: str) -> str:
    safe_filename = filename.replace("/", "_").replace("\\", "_")
    return f"{user_id}/{series_id}/{resume_id}/{safe_filename}"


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


def _parse_resume(filename: str, content: bytes) -> tuple[str, str]:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension == "pdf":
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
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unable to parse the uploaded PDF",
            ) from exc
        if not text.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="PDF contains no extractable text",
            )
        return SUPPORTED_TYPES[".pdf"], text.strip()

    if extension == "docx":
        if not content.startswith(b"PK"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="The uploaded file is not a valid DOCX document",
            )
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                entries = archive.infolist()
                if (
                    len(entries) > 2_000
                    or sum(entry.file_size for entry in entries) > 50 * 1024 * 1024
                ):
                    raise HTTPException(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        detail="DOCX document expands beyond the supported size",
                    )
            document = Document(io.BytesIO(content))
            text = "\n".join(
                paragraph.text for paragraph in document.paragraphs if paragraph.text
            )
            for table in document.tables:
                text += "\n" + "\n".join(
                    " | ".join(cell.text for cell in row.cells) for row in table.rows
                )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Unable to parse the uploaded DOCX document",
            ) from exc
        if not text.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="DOCX document contains no text",
            )
        return SUPPORTED_TYPES[".docx"], text.strip()

    if extension == "txt":
        try:
            text = content.decode("utf-8-sig").strip()
        except UnicodeDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Text resumes must be UTF-8 encoded",
            ) from exc
        if not text:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Text file contains no text",
            )
        return SUPPORTED_TYPES[".txt"], text

    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Supported resume formats are PDF, DOCX, and TXT",
    )


async def _delete_storage_object(
    client: httpx.AsyncClient,
    user: AuthenticatedUser,
    storage_path: str,
) -> None:
    path = quote(storage_path, safe="/")
    response = await client.delete(
        _service_url(f"/storage/v1/object/resumes/{path}"),
        headers=rest_headers(user),
    )
    if response.status_code not in (200, 204):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to clean up uploaded resume file",
        )


@router.get("", response_model=list[Resume])
async def list_resumes(
    user: AuthenticatedUser = current_user,
) -> list[dict[str, object]]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                _service_url("/rest/v1/resumes"),
                params={
                    "select": (
                        "id,series_id,original_filename,mime_type,file_size_bytes,"
                        "sha256,version_number,parser_version,status,"
                        "is_active,created_at"
                    ),
                    "order": "created_at.desc",
                },
                headers=rest_headers(user),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume service unavailable",
        ) from exc
    if response.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve resumes",
        )
    rows = response.json()
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid resume list response",
        )
    return cast(list[dict[str, object]], rows)


@router.post("", response_model=Resume, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: Annotated[UploadFile, File()],
    series_id: Annotated[UUID | None, Query()] = None,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    content = await _read_limited(file)
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    filename = re.sub(r"[\x00-\x1f\x7f]", "", filename).strip()
    if not filename or len(filename) > 255:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Resume filename must be between 1 and 255 characters",
        )
    mime_type, parsed_text = _parse_resume(filename, content)
    digest = hashlib.sha256(content).hexdigest()

    resume_id = uuid4()
    target_series_id = series_id or uuid4()
    version_number = 1
    prior_resume: dict[str, object] | None = None

    storage_path: str | None = None
    stored = False
    deactivated_id: str | None = None
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            if series_id:
                previous = await client.get(
                    _service_url("/rest/v1/resumes"),
                    params={
                        "select": "id,version_number,is_active",
                        "series_id": f"eq.{series_id}",
                        "order": "version_number.desc",
                        "limit": "1",
                    },
                    headers=rest_headers(user),
                )
                if previous.status_code != status.HTTP_200_OK:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Unable to check resume version history",
                    )
                previous_rows = previous.json()
                if not isinstance(previous_rows, list) or not previous_rows:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Resume series not found",
                    )
                if not isinstance(previous_rows[0], dict):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Invalid resume version response",
                    )
                prior_resume = cast(dict[str, object], previous_rows[0])
                previous_version = prior_resume.get("version_number")
                if not isinstance(previous_version, int):
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Invalid resume version response",
                    )
                version_number = previous_version + 1

            storage_path = _storage_path(user.id, target_series_id, resume_id, filename)
            encoded_path = quote(storage_path, safe="/")
            storage_response = await client.post(
                _service_url(f"/storage/v1/object/resumes/{encoded_path}"),
                content=content,
                headers=rest_headers(user)
                | {"Content-Type": mime_type, "x-upsert": "false"},
            )
            if storage_response.status_code not in (
                status.HTTP_200_OK,
                status.HTTP_201_CREATED,
            ):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to store uploaded resume",
                )
            stored = True

            prior_id = prior_resume.get("id") if prior_resume is not None else None
            if (
                isinstance(prior_id, str)
                and prior_resume is not None
                and prior_resume.get("is_active")
            ):
                deactivate = await client.patch(
                    _service_url("/rest/v1/resumes"),
                    params={"id": f"eq.{prior_id}", "is_active": "eq.true"},
                    headers=rest_headers(user) | {"Prefer": "return=minimal"},
                    json={"is_active": False},
                )
                if deactivate.status_code not in (200, 204):
                    await _delete_storage_object(client, user, storage_path)
                    stored = False
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail="Unable to update active resume version",
                    )
                deactivated_id = prior_id

            body = {
                "id": str(resume_id),
                "series_id": str(target_series_id),
                "user_id": user.id,
                "storage_path": storage_path,
                "original_filename": filename,
                "mime_type": mime_type,
                "file_size_bytes": len(content),
                "sha256": digest,
                "version_number": version_number,
                "parsed_text": parsed_text,
                "parsed_profile": {},
                "parser_version": PARSER_VERSION,
                "status": "READY",
                "is_active": True,
            }
            inserted = await client.post(
                _service_url("/rest/v1/resumes"),
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json=body,
            )
            if inserted.status_code not in (200, 201):
                if (
                    isinstance(prior_id, str)
                    and prior_resume is not None
                    and prior_resume.get("is_active")
                ):
                    await client.patch(
                        _service_url("/rest/v1/resumes"),
                        params={"id": f"eq.{prior_id}"},
                        headers=rest_headers(user) | {"Prefer": "return=minimal"},
                        json={"is_active": True},
                    )
                await _delete_storage_object(client, user, storage_path)
                stored = False
                if inserted.status_code == status.HTTP_409_CONFLICT:
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="A resume version was uploaded concurrently; retry",
                    )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to save uploaded resume metadata",
                )
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        async with httpx.AsyncClient(timeout=20.0) as cleanup_client:
            if stored and storage_path:
                await _delete_storage_object(cleanup_client, user, storage_path)
            if deactivated_id:
                await cleanup_client.patch(
                    _service_url("/rest/v1/resumes"),
                    params={"id": f"eq.{deactivated_id}"},
                    headers=rest_headers(user) | {"Prefer": "return=minimal"},
                    json={"is_active": True},
                )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume service unavailable",
        ) from exc

    rows = inserted.json()
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid saved resume response",
        )
    return cast(dict[str, object], rows[0])


@router.get("/{resume_id}/download", response_model=ResumeDownload)
async def download_resume(
    resume_id: UUID,
    user: AuthenticatedUser = current_user,
) -> dict[str, str]:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.get(
                _service_url("/rest/v1/resumes"),
                params={
                    "select": "storage_path",
                    "id": f"eq.{resume_id}",
                    "limit": "1",
                },
                headers=rest_headers(user),
            )
            if response.status_code != status.HTTP_200_OK:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to retrieve resume",
                )
            rows = response.json()
            if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Resume not found",
                )
            storage_path = rows[0].get("storage_path")
            if not isinstance(storage_path, str):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Invalid resume storage path",
                )
            signed = await client.post(
                _service_url(
                    f"/storage/v1/object/sign/resumes/{quote(storage_path, safe='/')}"
                ),
                headers=rest_headers(user),
                json={"expiresIn": 300},
            )
    except HTTPException:
        raise
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume service unavailable",
        ) from exc

    if signed.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to create resume download link",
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
        signed_url = _service_url(signed_path)
    else:
        signed_url = _service_url(f"/storage/v1/{signed_path.lstrip('/')}")
    return {"signed_url": signed_url}


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_resume(
    resume_id: UUID,
    user: AuthenticatedUser = current_user,
) -> None:
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.patch(
                _service_url("/rest/v1/resumes"),
                params={"id": f"eq.{resume_id}"},
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json={"is_active": False, "status": "ARCHIVED"},
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Resume service unavailable",
        ) from exc
    if response.status_code not in (200, 204):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to archive resume",
        )
    if response.status_code == status.HTTP_204_NO_CONTENT:
        return
    rows = response.json()
    if not isinstance(rows, list) or not rows:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )
