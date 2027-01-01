import hashlib
import statistics
import time

TARGET = 0.2  # секунди
PROBE = 200_000


def measure() -> float:
    start = time.perf_counter()
    hashlib.pbkdf2_hmac("sha256", b"lab01", b"lab01-salt", PROBE)
    return time.perf_counter() - start


elapsed = statistics.median(measure() for _ in range(7))
print(f"ITERATIONS = {round(PROBE * TARGET / elapsed, -3):.0f}")
