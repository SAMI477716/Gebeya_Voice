"""Audio preprocessing: any common format -> 16 kHz mono float samples -> ~30 s chunks.

Telegram voice notes are OGG/Opus; browsers (the Mini App) record WebM or MP4; users may also
send MP3, M4A, WAV or FLAC. ffmpeg decodes all of them. Speech models expect 16 kHz mono
audio and Whisper-style models read at most 30 seconds at a time, so long recordings are cut
into chunks of about 28-30 seconds at the quietest nearby moment, in order, so that words are
not cut in half where a pause exists.

Security: ffmpeg is run without a shell, with a restricted protocol list (local file or pipe
only), a time limit and an output-duration limit. Nothing from the audio is written to logs.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

TARGET_SAMPLE_RATE = 16_000
MAX_UPLOAD_BYTES = 20 * 1024 * 1024
MAX_DURATION_S = 180.0
MIN_DURATION_S = 0.5
CHUNK_MAX_S = 30.0
CHUNK_SEARCH_WINDOW_S = 2.0
MIN_LAST_CHUNK_S = 1.0
FRAME_S = 0.02
SILENCE_RMS = 1e-4
FFMPEG_TIMEOUT_S = 120

ALLOWED_EXTENSIONS = frozenset(
    {".ogg", ".oga", ".opus", ".mp3", ".m4a", ".mp4", ".aac", ".wav", ".flac", ".webm"}
)


class AudioError(Exception):
    """The audio could not be used. The message is safe to show to the user."""


@dataclass(frozen=True)
class AudioChunk:
    index: int
    start_s: float
    end_s: float
    samples: np.ndarray


@dataclass(frozen=True)
class PreparedAudio:
    samples: np.ndarray
    sample_rate: int
    duration_s: float
    chunks: tuple[AudioChunk, ...]


def _ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # noqa: BLE001 - fall back to a system install
        exe = shutil.which("ffmpeg")
        if exe:
            return exe
    raise AudioError("Audio conversion is not available on this server.")


# --------------------------------------------------------------------------- validation


def validate_audio_file(path: Path | str) -> Path:
    """Check that the path is a reasonably sized file with an accepted extension."""
    path = Path(path)
    if not path.is_file():
        raise AudioError("The audio file was not found.")
    if path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise AudioError("This audio format is not supported.")
    size = path.stat().st_size
    if size == 0:
        raise AudioError("The audio file is empty.")
    if size > MAX_UPLOAD_BYTES:
        raise AudioError("The audio file is too large.")
    return path.resolve()


# --------------------------------------------------------------------------- decoding


def decode_audio(source: Path | str | bytes, max_duration_s: float = MAX_DURATION_S) -> np.ndarray:
    """Decode a file (or raw bytes) to float32 mono samples at 16 kHz.

    Decoding stops a little after ``max_duration_s`` so a huge file cannot exhaust memory;
    the caller then rejects recordings that are too long.
    """
    command = [
        _ffmpeg_exe(), "-nostdin", "-hide_banner", "-loglevel", "error",
        "-protocol_whitelist", "file,pipe",
        "-i", "pipe:0" if isinstance(source, bytes) else str(Path(source).resolve()),
        "-vn", "-ac", "1", "-ar", str(TARGET_SAMPLE_RATE),
        "-t", str(max_duration_s + 1.0), "-f", "f32le", "-acodec", "pcm_f32le", "pipe:1",
    ]
    try:
        result = subprocess.run(
            command, input=source if isinstance(source, bytes) else None,
            capture_output=True, timeout=FFMPEG_TIMEOUT_S, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise AudioError("The audio took too long to process.") from exc
    except OSError as exc:
        logger.error("ffmpeg could not be started: %s", exc)
        raise AudioError("Audio conversion is not available on this server.") from exc
    if result.returncode != 0 or not result.stdout:
        logger.warning("ffmpeg could not decode the audio (exit %s)", result.returncode)
        raise AudioError("The audio could not be read. It may be damaged or in an unsupported format.")
    return np.frombuffer(result.stdout, dtype=np.float32).copy()


def write_wav(samples: np.ndarray, destination: Path | str) -> Path:
    """Write 16 kHz mono 16-bit PCM WAV."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    try:
        import soundfile as sf
    except Exception as exc:  # noqa: BLE001 - a text-only host has no libsndfile
        raise AudioError("Audio conversion is not available on this server.") from exc
    sf.write(str(destination), samples, TARGET_SAMPLE_RATE, subtype="PCM_16")
    return destination


def convert_to_wav(source: Path | str, destination: Path | str) -> Path:
    """Convert any supported audio file to a 16 kHz mono WAV file."""
    samples = decode_audio(validate_audio_file(source))
    return write_wav(samples, destination)


# --------------------------------------------------------------------------- chunking


def _quietest_point(samples: np.ndarray, lo: int, hi: int, frame: int) -> int:
    """Sample index of the quietest 20 ms frame in [lo, hi); the cut goes in its middle."""
    hi = min(hi, len(samples))
    if hi - lo < frame:
        return hi
    window = samples[lo:hi]
    n_frames = len(window) // frame
    frames = window[: n_frames * frame].reshape(n_frames, frame)
    rms = np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1))
    best = int(np.argmin(rms))  # first quietest frame
    return lo + best * frame + frame // 2


def split_into_chunks(
    samples: np.ndarray,
    sample_rate: int = TARGET_SAMPLE_RATE,
    max_chunk_s: float = CHUNK_MAX_S,
    search_window_s: float = CHUNK_SEARCH_WINDOW_S,
    min_last_chunk_s: float = MIN_LAST_CHUNK_S,
) -> list[AudioChunk]:
    """Cut audio into ordered chunks of at most ``max_chunk_s`` seconds.

    Each cut is placed at the quietest moment in the last ``search_window_s`` seconds of a
    chunk (so chunks are roughly 28-30 s), which is where a pause between words is most
    likely. Every sample belongs to exactly one chunk, in order.
    """
    max_len = int(max_chunk_s * sample_rate)
    window = int(search_window_s * sample_rate)
    frame = int(FRAME_S * sample_rate)
    min_last = int(min_last_chunk_s * sample_rate)
    bounds: list[tuple[int, int]] = []
    start = 0
    while len(samples) - start > max_len:
        cut = _quietest_point(samples, start + max_len - window, start + max_len, frame)
        bounds.append((start, cut))
        start = cut
    bounds.append((start, len(samples)))

    # Never leave a tiny final fragment: re-cut the last two chunks near their midpoint.
    if len(bounds) >= 2 and bounds[-1][1] - bounds[-1][0] < min_last:
        first_start, _ = bounds[-2]
        end = bounds[-1][1]
        mid = (first_start + end) // 2
        cut = _quietest_point(samples, mid - window // 2, mid + window // 2, frame)
        bounds[-2:] = [(first_start, cut), (cut, end)]

    return [
        AudioChunk(i, a / sample_rate, b / sample_rate, samples[a:b])
        for i, (a, b) in enumerate(bounds)
    ]


# --------------------------------------------------------------------------- entry points


def prepare_samples(samples: np.ndarray, max_duration_s: float = MAX_DURATION_S) -> PreparedAudio:
    """Validate decoded samples and split them into chunks."""
    duration = len(samples) / TARGET_SAMPLE_RATE
    if duration < MIN_DURATION_S:
        raise AudioError("The recording is too short.")
    if duration > max_duration_s:
        raise AudioError(f"The recording is too long (maximum {int(max_duration_s)} seconds).")
    if float(np.sqrt(np.mean(samples.astype(np.float64) ** 2))) < SILENCE_RMS:
        raise AudioError("The recording is silent.")
    return PreparedAudio(samples, TARGET_SAMPLE_RATE, duration, tuple(split_into_chunks(samples)))


def prepare_audio(path: Path | str, max_duration_s: float = MAX_DURATION_S) -> PreparedAudio:
    """Validate, decode and chunk an audio file for speech recognition."""
    return prepare_samples(decode_audio(validate_audio_file(path), max_duration_s), max_duration_s)
