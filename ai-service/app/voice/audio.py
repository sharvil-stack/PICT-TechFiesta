"""Validate uploads and convert to 16 kHz mono WAV (ffmpeg only when the input is not WAV)."""
from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from app.api.errors import ServiceError


def sniff(data: bytes) -> str | None:
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "wav"
    if data[:4] == b"\x1aE\xdf\xa3":
        return "webm"
    if data[:4] == b"OggS":
        return "ogg"
    if data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2"):
        return "mp3"
    if data[4:8] == b"ftyp":
        return "m4a"
    return None


def prepare(data: bytes, max_mb: float, max_seconds: int) -> tuple[bytes, float]:
    if not data:
        raise ServiceError("VALIDATION_ERROR", "The audio file is empty.", 422)
    if len(data) > max_mb * 1024 * 1024:
        raise ServiceError("VALIDATION_ERROR", f"Audio is larger than {max_mb} MB.", 413)
    kind = sniff(data)
    if kind is None:
        raise ServiceError("VALIDATION_ERROR", "Use webm, ogg, wav, mp3 or m4a audio.", 415)
    if kind != "wav":
        if shutil.which("ffmpeg") is None:  # no ffmpeg: size limit only, providers accept these formats directly
            return data, 0.0
        data = convert(data, kind, max_seconds)
    try:
        with wave.open(io.BytesIO(data)) as w:
            seconds = w.getnframes() / w.getframerate()
    except (wave.Error, EOFError, ZeroDivisionError) as e:
        raise ServiceError("VALIDATION_ERROR", "The WAV file cannot be read.", 422) from e
    if seconds > max_seconds:
        raise ServiceError("VALIDATION_ERROR", f"Audio is longer than {max_seconds} seconds.", 422)
    return data, seconds


def convert(data: bytes, kind: str, max_seconds: int) -> bytes:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise ServiceError("STT_FAILED", "ffmpeg is not installed on the server. See README, 'ffmpeg'.", 503)
    with tempfile.TemporaryDirectory() as tmp:
        source, target = Path(tmp) / f"in.{kind}", Path(tmp) / "out.wav"
        source.write_bytes(data)
        try:
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(source), "-t",
                            str(max_seconds + 1), "-ac", "1", "-ar", "16000", str(target)],
                           check=True, capture_output=True, timeout=20)
        except (subprocess.SubprocessError, OSError) as e:
            raise ServiceError("STT_FAILED", "The audio could not be converted.", 422) from e
        return target.read_bytes()
