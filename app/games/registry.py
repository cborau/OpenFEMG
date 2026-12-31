"""Trusted built-ins. Register a factory and a painter, never a shared game object."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

from PySide6.QtGui import QPainter

from .art import draw_garden, draw_glider
from .engine import Game
from .garden import Garden
from .glider import Glider

G = TypeVar("G", bound=Game)


@dataclass(frozen=True)
class GameSpec(Generic[G]):
    title: str
    instructions: str
    create: Callable[[], G]
    paint: Callable[[QPainter, G], None]
    target: Callable[[G], tuple[float, float] | None] = lambda game: None


GAMES = (
    GameSpec(
        "Sky Glider",
        "Fly through six rings. Match the white line to the green band and let the plane catch up. Relax to descend.",
        Glider,
        draw_glider,
        Glider.band,
    ),
    GameSpec(
        "Quiet Garden",
        "Grow four flowers. Keep the marker in the green band, then return to rest.",
        Garden,
        draw_garden,
        lambda g: (0, g.rest) if g.releasing else (g.low, g.high),
    ),
)
