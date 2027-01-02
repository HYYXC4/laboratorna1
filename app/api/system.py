import asyncio
import hashlib
import time

from fastapi import APIRouter, Query, Response

from app.api.deps import AppSettings
from app.schemas.system import Digest, Health, Waited

# перевірка життєздатності та вимірювальні маршрути з першої роботи
router = APIRouter(tags=["system"])


@router.get("/health")
async def health() -> Health:
    return Health(status="ok")


@router.get("/sync", include_in_schema=False)
async def slow_sync(settings: AppSettings) -> Waited:
    time.sleep(settings.wait_seconds)  # навмисно блокує цикл подій
    return Waited(waited=settings.wait_seconds)


@router.get("/async", include_in_schema=False)
async def slow_async(settings: AppSettings) -> Waited:
    await asyncio.sleep(settings.wait_seconds)
    return Waited(waited=settings.wait_seconds)


@router.get("/hash", include_in_schema=False)
async def make_hash(
    response: Response, settings: AppSettings, text: str = Query("lab01", max_length=100)
) -> Digest:
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    digest = hashlib.pbkdf2_hmac("sha256", text.encode(), b"lab01-salt", settings.hash_iterations).hex()
    wall = time.perf_counter() - wall_start
    response.headers["X-CPU-Share"] = f"{(time.process_time() - cpu_start) / wall:.2f}"
    return Digest(digest=digest)
