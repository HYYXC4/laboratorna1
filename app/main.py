import asyncio
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, Response

from app.api import delivery, issue, part, supplier, system, workshop
from app.core.config import Settings
from app.core.watchdog import watchdog
from app.repos.store import Store


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # ресурси, що живуть довше за один запит
    app.state.store = Store()
    task = asyncio.create_task(watchdog(0.1))
    yield
    task.cancel()
    with suppress(asyncio.CancelledError):
        await task
    app.state.store.clear()


def create_app() -> FastAPI:
    settings = Settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.state.settings = settings

    @app.middleware("http")
    async def add_process_time(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Process-Time"] = f"{(time.perf_counter() - start) * 1000:.1f}"
        return response

    app.include_router(system.router)
    for router in (part.router, part.admin_router, supplier.router, delivery.router, workshop.router, issue.router):
        app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
