import asyncio
import hashlib
import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response

WAIT = 0.2  # однакове очікування для /sync та /async
ITERATIONS = 79_000  

logger = logging.getLogger("uvicorn.error")


async def watchdog(threshold: float, interval: float = 0.05) -> None:
    # Прокидається кожні 50 мс; якщо прокинулась пізніше, цикл подій був зайнятий
    while True:
        start = time.perf_counter()
        await asyncio.sleep(interval)
        lag = time.perf_counter() - start - interval
        if lag > threshold:
            logger.warning("цикл подій був заблокований %.0f мс", lag * 1000)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # сторож стартує разом із воркером і скасовується при зупинці
    task = asyncio.create_task(watchdog(0.1))
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task


app = FastAPI(title="Склад автозапчастин", lifespan=lifespan)


@app.middleware("http")
async def add_process_time(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # час усередині застосунку в мілісекундах, без черги перед ним
    start = time.perf_counter()
    response = await call_next(request)
    response.headers["X-Process-Time"] = f"{(time.perf_counter() - start) * 1000:.1f}"
    return response


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/sync")
async def slow_sync() -> dict[str, float]:
    time.sleep(WAIT)  # навмисно блокує цикл подій
    return {"waited": WAIT}


@app.get("/async")
async def slow_async() -> dict[str, float]:
    await asyncio.sleep(WAIT)  # віддає керування циклу подій
    return {"waited": WAIT}


def _hash(text: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", text.encode(), b"lab01-salt", ITERATIONS).hex()


@app.get("/hash")
async def make_hash(response: Response, text: str = "lab01") -> dict[str, str]:
    wall_start, cpu_start = time.perf_counter(), time.process_time()
    digest = _hash(text)  # обчислення прямо в циклі подій
    wall = time.perf_counter() - wall_start
    cpu = time.process_time() - cpu_start
    response.headers["X-CPU-Share"] = f"{cpu / wall:.2f}"
    return {"digest": digest}
