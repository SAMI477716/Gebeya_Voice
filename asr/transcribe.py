"""Speech recognition with Hugging Face Whisper-family models.

``Transcriber`` is the interface the services depend on, so tests (and a future second
engine such as Omnilingual ASR) can be swapped in. ``WhisperTranscriber`` is the real
implementation. It loads the model lazily, once, and transcribes audio chunk by chunk in
order. Nothing in this module logs audio content or transcripts.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Protocol

import numpy as np

from audio.preprocess import TARGET_SAMPLE_RATE, AudioChunk

logger = logging.getLogger(__name__)

# Per-model generation settings. Whisper models normally need a language hint; BuzzASR's
# model card says its language/task prompt is already baked into the generation config.
MODEL_PROFILES: dict[str, dict[str, Any]] = {
    "chappM/whisper-amharic-small-v2": {"language": "amharic", "task": "transcribe"},
    "BuzzASR/amharic": {"no_repeat_ngram_size": 3, "repetition_penalty": 1.2},
}
DEFAULT_PROFILE: dict[str, Any] = {"language": "amharic", "task": "transcribe"}
MAX_NEW_TOKENS = 440  # Ethiopic text uses many tokens per word; the model limit is 448


class ASRError(Exception):
    """Speech recognition failed. The message is safe to show to the user."""


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    chunk_texts: tuple[str, ...]
    model_id: str
    model_revision: str | None
    audio_seconds: float
    runtime_s: float
    device: str = "cpu"
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def real_time_factor(self) -> float:
        """Processing time divided by audio length (below 1.0 is faster than real time)."""
        return self.runtime_s / self.audio_seconds if self.audio_seconds else 0.0


class Transcriber(Protocol):
    model_id: str

    def transcribe(self, chunks: list[AudioChunk]) -> TranscriptionResult: ...


class WhisperTranscriber:
    def __init__(
        self,
        model_id: str,
        hf_token: str | None = None,
        device: str | None = None,
        generation_overrides: dict[str, Any] | None = None,
        num_threads: int | None = None,
        dtype: str | None = None,
    ) -> None:
        self.model_id = model_id
        self._requested_dtype = dtype
        self._token = hf_token
        self._requested_device = device
        self._generation = {**MODEL_PROFILES.get(model_id, DEFAULT_PROFILE), **(generation_overrides or {})}
        self._num_threads = num_threads
        self._model = None
        self._processor = None
        self.device = "cpu"
        self.model_revision: str | None = None

    # -- loading -----------------------------------------------------------------------

    def load(self) -> None:
        if self._model is not None:
            return
        try:
            import torch
            from transformers import WhisperForConditionalGeneration, WhisperProcessor

            self.device = self._requested_device or ("cuda" if torch.cuda.is_available() else "cpu")
            torch.set_num_threads(self._num_threads or os.cpu_count() or 1)
            started = time.perf_counter()
            self._processor = WhisperProcessor.from_pretrained(self.model_id, token=self._token)
            # Some checkpoints are stored in half precision, which CPUs cannot run.
            dtype = getattr(torch, self._requested_dtype) if self._requested_dtype else (
                torch.float16 if self.device == "cuda" else torch.float32)
            self._model = WhisperForConditionalGeneration.from_pretrained(
                self.model_id, token=self._token, dtype=dtype).to(self.device).eval()
            self.model_revision = self._resolve_revision()
            logger.info("ASR model %s loaded on %s in %.1fs", self.model_id, self.device,
                        time.perf_counter() - started)
        except Exception as exc:  # noqa: BLE001 - any load failure is reported the same way
            logger.error("Could not load ASR model %s: %s", self.model_id, type(exc).__name__)
            raise ASRError("The speech recognition model could not be loaded.") from exc

    def _resolve_revision(self) -> str | None:
        """Commit hash of the weights in use, so results can be tied to an exact model version."""
        revision = getattr(self._model.config, "_commit_hash", None)
        if revision:
            return revision
        try:
            from huggingface_hub import HfApi

            return HfApi(token=self._token).model_info(self.model_id).sha
        except Exception:  # noqa: BLE001 - offline use is fine; the revision is only metadata
            return None

    # -- inference ---------------------------------------------------------------------

    def _transcribe_samples(self, samples: np.ndarray) -> str:
        import torch

        features = self._processor(  # type: ignore[misc]
            samples, sampling_rate=TARGET_SAMPLE_RATE, return_tensors="pt"
        ).input_features.to(self.device, dtype=self._model.dtype)
        with torch.inference_mode():
            ids = self._model.generate(  # type: ignore[union-attr]
                features, max_new_tokens=MAX_NEW_TOKENS, num_beams=1, **self._generation)
        return self._processor.batch_decode(ids, skip_special_tokens=True)[0].strip()  # type: ignore[union-attr]

    def transcribe(self, chunks: list[AudioChunk]) -> TranscriptionResult:
        if not chunks:
            raise ASRError("There is no audio to transcribe.")
        self.load()
        started = time.perf_counter()
        try:
            texts = tuple(self._transcribe_samples(chunk.samples) for chunk in chunks)
        except ASRError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error("ASR inference failed: %s", type(exc).__name__)
            raise ASRError("Speech recognition failed. Please try again.") from exc
        runtime = time.perf_counter() - started
        duration = sum(len(c.samples) for c in chunks) / TARGET_SAMPLE_RATE
        return TranscriptionResult(
            text=" ".join(t for t in texts if t), chunk_texts=texts, model_id=self.model_id,
            model_revision=self.model_revision, audio_seconds=duration, runtime_s=runtime,
            device=self.device,
        )


@lru_cache(maxsize=2)
def get_transcriber(model_id: str, hf_token: str | None = None, dtype: str | None = None) -> WhisperTranscriber:
    """One shared, lazily loaded transcriber per model (the bot and dashboard reuse it)."""
    return WhisperTranscriber(model_id, hf_token, dtype=dtype)
