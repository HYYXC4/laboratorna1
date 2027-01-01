import asyncio
import logging
import time

logger = logging.getLogger("uvicorn.error")


async def watchdog(threshold: float, interval: float = 0.05) -> None:
    # якщо прокинулись пізніше, ніж мали, цикл подій був зайнятий
    while True:
        start = time.perf_counter()
        await asyncio.sleep(interval)
        lag = time.perf_counter() - start - interval
        if lag > threshold:
            logger.warning("цикл подій був заблокований %.0f мс", lag * 1000)
