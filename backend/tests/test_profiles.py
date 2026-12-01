from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.core.config import settings
from app.main import app


class FakeAsyncClient:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.responses: list[httpx.Response] = []

    async def __aenter__(self) -> FakeAsyncClient:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        if "/auth/v1/user" in url:
            return httpx.Response(200, json={"id": "user-a"})
        if "/rest/v1/profiles" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "user-a",
                        "display_name": "Test User",
                        "timezone": "Asia/Kolkata",
                        "daily_application_limit": 5,
                        "created_at": "2026-12-01T00:00:00Z",
                        "updated_at": "2026-12-01T00:00:00Z",
                    }
                ],
            )
        raise AssertionError(f"Unexpected GET URL: {url}")

    async def patch(self, url: str, **kwargs: Any) -> httpx.Response:
        body = kwargs["json"]
        return httpx.Response(
            200,
            json=[
                {
                    "id": "user-a",
                    "display_name": body.get("display_name", "Test User"),
                    "timezone": body.get("timezone", "Asia/Kolkata"),
                    "daily_application_limit": body.get("daily_application_limit", 5),
                    "created_at": "2026-12-01T00:00:00Z",
                    "updated_at": "2026-12-01T00:00:00Z",
                }
            ],
        )


@pytest.fixture(autouse=True)
def configure_supabase(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "supabase_url", "https://project.supabase.co")
    monkeypatch.setattr(
        settings.supabase_anon_key,
        "get_secret_value",
        lambda: "publishable-test-key",
    )
    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)


def test_profile_requires_bearer_token() -> None:
    client = TestClient(app)

    response = client.get("/api/v1/profiles/me")

    assert response.status_code == 401
    assert response.json() == {"detail": "Missing bearer token"}


def test_get_profile_uses_authenticated_user() -> None:
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id="user-a",
        access_token="valid-token",
    )
    client = TestClient(app)
    try:
        response = client.get(
            "/api/v1/profiles/me",
            headers={"Authorization": "Bearer valid-token"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["id"] == "user-a"


def test_update_profile_rejects_unknown_fields() -> None:
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        user_id="user-a",
        access_token="valid-token",
    )
    client = TestClient(app)
    try:
        response = client.patch(
            "/api/v1/profiles/me",
            headers={"Authorization": "Bearer valid-token"},
            json={"id": "user-b"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
