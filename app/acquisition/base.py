from collections.abc import Callable
from typing import Protocol

from app.data.models import Sample


class DataSource(Protocol):
    async def run(self, emit: Callable[[Sample], None], status: Callable[[str], None]): ...
