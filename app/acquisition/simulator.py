import asyncio
import math
import random
import time

from app.data.models import Sample


class Simulator:
    async def run(self, emit, status):
        status("Simulator: connected (100 Hz)")
        origin = time.perf_counter()
        while True:
            now = time.perf_counter()
            t = now - origin
            contraction = max(0, math.sin(t * 1.1)) ** 3
            emit(
                Sample(
                    now,
                    max(0, 30 + 650 * contraction + random.gauss(0, 9)),
                    max(0, 35 + 440 * contraction + random.gauss(0, 12)),
                )
            )
            await asyncio.sleep(0.01)
