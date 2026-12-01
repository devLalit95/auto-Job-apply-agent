from fastapi import FastAPI

from app.api.routes.profiles import router as profiles_router
from app.core.config import settings

app = FastAPI(title=settings.app_name)
app.include_router(profiles_router, prefix=settings.api_v1_prefix)


@app.get(f"{settings.api_v1_prefix}/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
