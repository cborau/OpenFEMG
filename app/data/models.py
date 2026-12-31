from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    host_time: float
    channel_1: float | None
    channel_2: float | None = None
    device_time: float | None = None
