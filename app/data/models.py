from dataclasses import dataclass
from typing import Optional

@dataclass(frozen=True)
class Sample:
    host_time: float
    channel_1: Optional[float]
    channel_2: Optional[float] = None
    device_time: Optional[float] = None
