from datetime import datetime
from typing import cast

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.dependencies import AuthenticatedUser, get_current_user
from app.core.config import settings

router = APIRouter(prefix="/profiles", tags=["profiles"])
current_user = Depends(get_current_user)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = None
    timezone: str | None = None
    daily_application_limit: int | None = Field(default=None, ge=1, le=100)


class Profile(BaseModel):
    id: str
    display_name: str | None = None
    timezone: str
    daily_application_limit: int
    created_at: datetime
    updated_at: datetime


def rest_headers(user: AuthenticatedUser) -> dict[str, str]:
    return {
        "apikey": settings.supabase_anon_key.get_secret_value(),
        "Authorization": f"Bearer {user.access_token}",
        "Content-Type": "application/json",
    }


@router.get("/me", response_model=Profile)
async def get_my_profile(
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    if not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{settings.supabase_url.rstrip('/')}/rest/v1/profiles",
                params={"select": "*", "id": f"eq.{user.id}"},
                headers=rest_headers(user),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Profile service unavailable",
        ) from exc

    if response.status_code != status.HTTP_200_OK:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to retrieve profile",
        )

    rows = response.json()
    if not isinstance(rows, list) or len(rows) != 1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )

    row = rows[0]
    if not isinstance(row, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid profile response",
        )
    return cast(dict[str, object], row)


@router.patch("/me", response_model=Profile)
async def update_my_profile(
    changes: ProfileUpdate,
    user: AuthenticatedUser = current_user,
) -> dict[str, object]:
    if not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )

    body = changes.model_dump(exclude_none=True)
    if not body:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="No profile fields supplied",
        )

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.patch(
                f"{settings.supabase_url.rstrip('/')}/rest/v1/profiles",
                params={"id": f"eq.{user.id}"},
                headers=rest_headers(user) | {"Prefer": "return=representation"},
                json=body,
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Profile service unavailable",
        ) from exc

    if response.status_code not in (
        status.HTTP_200_OK,
        status.HTTP_204_NO_CONTENT,
    ):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to update profile",
        )

    rows = response.json()
    if not isinstance(rows, list) or len(rows) != 1:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not found",
        )

    row = rows[0]
    if not isinstance(row, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Invalid profile response",
        )
    return cast(dict[str, object], row)
