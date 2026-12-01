from __future__ import annotations

import shutil
from datetime import UTC, datetime
from io import BytesIO
from typing import Any

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.api.routes import job_posts
from app.core.config import settings
from app.main import app


class FakeAsyncClient:
    rows: list[dict[str, object]] = []
    stored_objects: list[str] = []

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        pass

    async def __aenter__(self) -> FakeAsyncClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def post(self, url: str, **kwargs: Any) -> httpx.Response:
        if "/storage/v1/object/sign/" in url:
            path = url.split("/object/sign/", 1)[1]
            return httpx.Response(
                200,
                json={"signedURL": f"/object/sign/{path}?token=temporary"},
            )
        if "/storage/v1/object/job-posts/" in url:
            self.stored_objects.append(url)
            return httpx.Response(200, json={"Key": "stored"})

        row = dict(kwargs["json"])
        row["created_at"] = datetime.now(UTC).isoformat()
        self.rows.append(row)
        return httpx.Response(201, json=[row])

    async def get(
        self, url: str, *, params: dict[str, str], **kwargs: Any
    ) -> httpx.Response:
        if "id" in params:
            post_id = params["id"].removeprefix("eq.")
            matching = [row for row in self.rows if row["id"] == post_id]
            return httpx.Response(200, json=matching[:1])
        return httpx.Response(200, json=self.rows)

    async def delete(self, url: str, **kwargs: Any) -> httpx.Response:
        return httpx.Response(200)


def create_text_pdf(text: str) -> bytes:
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length "
        + str(len(stream)).encode()
        + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode())
        output.extend(body + b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010} 00000 n \n".encode())
    output.extend(
        (
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode()
    )
    return bytes(output)


@pytest.fixture(autouse=True)
def configure_job_post_api(monkeypatch: pytest.MonkeyPatch):
    FakeAsyncClient.rows = []
    FakeAsyncClient.stored_objects = []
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


def test_create_and_list_text_job_post() -> None:
    client = TestClient(app)
    created = client.post(
        "/api/v1/job-posts",
        json={"text": "Senior engineer. Python and distributed systems."},
    )

    assert created.status_code == 201
    post = created.json()
    assert post["input_type"] == "TEXT"
    assert post["extraction_status"] == "READY"
    assert post["extracted_text"] == "Senior engineer. Python and distributed systems."

    listed = client.get("/api/v1/job-posts")
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    assert listed.json()[0]["id"] == post["id"]


def test_upload_png_extracts_text_and_stores_private_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        job_posts.pytesseract,
        "image_to_string",
        lambda *args, **kwargs: "Platform engineer with Python experience",
    )
    image = Image.new("RGB", (10, 10), color="white")
    content = BytesIO()
    image.save(content, format="PNG")

    client = TestClient(app)
    response = client.post(
        "/api/v1/job-posts/upload",
        files={"file": ("job.png", content.getvalue(), "image/png")},
    )

    assert response.status_code == 201
    assert response.json()["input_type"] == "IMAGE"
    assert (
        response.json()["extracted_text"] == "Platform engineer with Python experience"
    )
    assert len(FakeAsyncClient.stored_objects) == 1
    assert "/storage/v1/object/job-posts/user-a/" in FakeAsyncClient.stored_objects[0]


@pytest.mark.skipif(
    shutil.which("tesseract") is None,
    reason="Tesseract OCR executable is not installed",
)
def test_real_ocr_extracts_text_from_png() -> None:
    image = Image.new("RGB", (1000, 180), color="white")
    draw = ImageDraw.Draw(image)
    draw.text(
        (20, 45),
        "Senior Python Engineer",
        fill="black",
        font=ImageFont.load_default(size=48),
    )
    content = BytesIO()
    image.save(content, format="PNG")

    mime_type, extracted = job_posts._extract_image(content.getvalue())

    assert mime_type == "image/png"
    assert "Senior" in extracted
    assert "Engineer" in extracted


def test_rejects_non_pdf_content() -> None:
    with pytest.raises(HTTPException) as error:
        job_posts._extract_pdf(b"not a pdf")

    assert error.value.status_code == 415


def test_extracts_text_from_pdf() -> None:
    extracted = job_posts._extract_pdf(create_text_pdf("Senior Engineer Python"))

    assert extracted == "Senior Engineer Python"


def test_text_job_post_rejects_short_content() -> None:
    client = TestClient(app)
    response = client.post("/api/v1/job-posts", json={"text": "  short "})

    assert response.status_code == 422
