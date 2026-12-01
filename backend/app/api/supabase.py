from urllib.parse import quote

import httpx
from fastapi import HTTPException, status

from app.api.dependencies import AuthenticatedUser
from app.core.config import settings


def supabase_url(path: str) -> str:
    if not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )
    return f"{settings.supabase_url.rstrip('/')}{path}"


def rest_headers(user: AuthenticatedUser) -> dict[str, str]:
    return {
        "apikey": settings.supabase_anon_key.get_secret_value(),
        "Authorization": f"Bearer {user.access_token}",
        "Content-Type": "application/json",
    }


async def delete_storage_object(
    client: httpx.AsyncClient,
    user: AuthenticatedUser,
    bucket: str,
    object_path: str,
) -> None:
    encoded_path = quote(object_path, safe="/")
    response = await client.delete(
        supabase_url(f"/storage/v1/object/{bucket}/{encoded_path}"),
        headers=rest_headers(user),
    )
    if response.status_code not in (200, 204):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unable to clean up uploaded file",
        )
