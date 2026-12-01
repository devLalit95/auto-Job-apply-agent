from __future__ import annotations

from datetime import UTC, datetime
from io import BytesIO
from typing import Any
from uuid import UUID

import httpx
import pytest
from docx import Document
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.api.routes.resumes import _parse_resume
from app.core.config import settings
from app.main import app


class FakeAsyncClient:
    rows: list[dict[str, object]] = []
    requests: list[tuple[str, dict[str, Any]]] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    async def __aenter__(self) -> FakeAsyncClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def get(
        self, url: str, *, params: dict[str, str], **kwargs: Any
    ) -> httpx.Response:
        if "series_id" in params:
            series_id = params["series_id"].removeprefix("eq.")
            matching = [row for row in self.rows if row["series_id"] == series_id]
            matching.sort(key=lambda row: int(row["version_number"]), reverse=True)
            return httpx.Response(200, json=matching[:1])
        if "id" in params:
            resume_id = params["id"].removeprefix("eq.")
            matching = [
                {"storage_path": row["storage_path"]}
                for row in self.rows
                if row["id"] == resume_id
            ]
            return httpx.Response(200, json=matching[:1])
        raise AssertionError(f"Unexpected GET request: {url}")

    async def post(self, url: str, **kwargs: Any) -> httpx.Response:
        if "/storage/v1/object/" in url:
            if "/object/sign/" in url:
                path = url.split("/object/sign/", 1)[1]
                return httpx.Response(
                    200,
                    json={"signedURL": f"/object/sign/{path}?token=temporary"},
                )
            self.requests.append(("storage", kwargs))
            return httpx.Response(200, json={"Key": "stored"})

        body = kwargs["json"]
        row = dict(body)
        row["created_at"] = datetime.now(UTC).isoformat()
        self.rows.append(row)
        self.requests.append(("insert", kwargs))
        return httpx.Response(201, json=[row])

    async def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        params = kwargs.get("params", {})
        body = kwargs["json"]
        for row in self.rows:
            if params.get("id") == f"eq.{row['id']}":
                row.update(body)
        self.requests.append(("patch", kwargs))
        return httpx.Response(204)

    async def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        self.requests.append(("delete", kwargs))
        return httpx.Response(200)


@pytest.fixture(autouse=True)
def configure_resume_api(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeAsyncClient.rows = []
    FakeAsyncClient.requests = []
    monkeypatch.setattr(settings, "supabase_url", "https://project.supabase.co")
    monkeypatch.setattr(
        settings.supabase_anon_key,
        "get_secret_value",
        lambda: "publishable-test-key",
    )
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id="user-a",
        access_token="valid-token",
    )
    yield
    app.dependency_overrides.clear()


def test_parse_text_resume() -> None:
    mime_type, parsed_text = _parse_resume("resume.txt", b"Python engineer")

    assert mime_type == "text/plain"
    assert parsed_text == "Python engineer"


def test_parse_docx_resume() -> None:
    document = Document()
    document.add_paragraph("Python engineer")
    content = BytesIO()
    document.save(content)

    mime_type, parsed_text = _parse_resume("resume.docx", content.getvalue())

    assert mime_type == (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert parsed_text == "Python engineer"


def test_rejects_mismatched_pdf_content() -> None:
    with pytest.raises(HTTPException) as error:
        _parse_resume("resume.pdf", b"not a pdf")
    assert error.value.status_code == 415


def test_upload_rejects_unknown_resume_series() -> None:
    client = TestClient(app)
    response = client.post(
        "/api/v1/resumes?series_id=0fbd30ad-c1ad-4532-bf03-c1a2629dd920",
        files={"file": ("resume.txt", b"new version", "text/plain")},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Resume series not found"
    assert FakeAsyncClient.requests == []


def test_upload_enforces_configured_file_size(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "max_upload_size_mb", 1)
    client = TestClient(app)
    response = client.post(
        "/api/v1/resumes",
        files={"file": ("resume.txt", b"x" * (1024 * 1024 + 1), "text/plain")},
    )

    assert response.status_code == 413


def test_upload_creates_new_resume_version_series() -> None:
    client = TestClient(app)
    first = client.post(
        "/api/v1/resumes",
        files={"file": ("resume.txt", b"first version", "text/plain")},
    )

    assert first.status_code == 201
    first_data = first.json()
    assert first_data["version_number"] == 1
    assert first_data["is_active"] is True
    assert first_data["status"] == "READY"

    series_id = UUID(first_data["series_id"])
    second = client.post(
        f"/api/v1/resumes?series_id={series_id}",
        files={"file": ("resume.txt", b"second version", "text/plain")},
    )

    assert second.status_code == 201
    second_data = second.json()
    assert second_data["series_id"] == str(series_id)
    assert second_data["version_number"] == 2
    assert second_data["is_active"] is True
    assert FakeAsyncClient.rows[0]["is_active"] is False


def test_download_url_uses_supabase_storage_path_prefix() -> None:
    client = TestClient(app)
    uploaded = client.post(
        "/api/v1/resumes",
        files={"file": ("resume.txt", b"downloadable resume", "text/plain")},
    )
    resume_id = uploaded.json()["id"]

    response = client.get(f"/api/v1/resumes/{resume_id}/download")

    assert response.status_code == 200
    assert response.json()["signed_url"].startswith(
        "https://project.supabase.co/storage/v1/object/sign/resumes/"
    )
