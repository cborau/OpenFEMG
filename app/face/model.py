"""Explicit, checksum-verified setup for the optional MediaPipe model."""

import hashlib
from pathlib import Path
from urllib.request import urlopen

DEFAULT_MODEL = Path(__file__).resolve().parents[2] / "models" / "face_landmarker.task"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task"
SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"


def verify(data: bytes):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Unexpected face model. Check the file against the model card.")


def install(path: Path = DEFAULT_MODEL):
    if path.exists():
        verify(path.read_bytes())
        return
    with urlopen(MODEL_URL, timeout=60) as response:
        data = response.read(4_000_000)
    verify(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as file:
        file.write(data)


if __name__ == "__main__":
    try:
        install()
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Face model setup failed: {exc}") from exc
    print(f"Verified face model at {DEFAULT_MODEL}")
