"""Evaluate an Amharic ASR model on unseen Leyu clips.

    python -m eval.run_asr_eval --model chappM/whisper-amharic-small-v2 --per-dialect 8

Every model is scored on the same clips (fixed seed). Clips are drawn from the public Leyu
Amharic datasets (CC BY 4.0, attribution to Leyu). Neither candidate model lists Leyu among
its training data, so these clips are unseen. Audio is decoded in memory and is never written
to disk. Results go to data/eval/*.json (git-ignored) and optionally to the asr_runs table.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
import time
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from asr.transcribe import Transcriber, WhisperTranscriber
from audio.preprocess import CHUNK_MAX_S, TARGET_SAMPLE_RATE, decode_audio, split_into_chunks
from config import PROJECT_ROOT, load_settings
from eval.metrics import ErrorRates, corpus_error_rates, utterance_error_rates
from eval.sampling import select_clips
from leyu import hf_public
from logging_config import setup_logging

logger = logging.getLogger(__name__)

EVAL_DIR = PROJECT_ROOT / "data" / "eval"
MAX_CLIP_SECONDS = 120.0


@dataclass
class ClipResult:
    clip_ref: str
    dialect: str
    gender: str
    audio_seconds: float
    n_chunks: int
    reference: str
    hypothesis: str
    wer: float
    cer: float
    runtime_s: float


def build_sample(
    dialects: list[str], per_dialect: int, seed: int, shard_index: int, token: str | None
) -> list[tuple[hf_public.ClipMeta, np.ndarray]]:
    """Select clips (deduplicated across dialects) and decode them in memory."""
    seen: set[str] = set()
    per_dialect_clips: dict[str, list[tuple[hf_public.ClipMeta, np.ndarray]]] = {}
    for dialect in dialects:
        shards = hf_public.list_shards(dialect, token)
        shard = shards[min(shard_index, len(shards) - 1)]
        logger.info("Fetching %s %s", dialect, shard)
        path = hf_public.download_shard(dialect, shard, token)
        chosen = select_clips(hf_public.read_metadata(dialect, shard, path), per_dialect,
                              seed=seed, seen_texts=seen)
        audio = hf_public.read_audio_bytes(path, [c.row for c in chosen])
        decoded = []
        for clip in chosen:
            samples = decode_audio(audio[clip.row], MAX_CLIP_SECONDS)
            if 1.0 <= len(samples) / TARGET_SAMPLE_RATE <= MAX_CLIP_SECONDS:
                decoded.append((clip, samples))
        per_dialect_clips[dialect] = decoded
    # Interleave dialects so a --max-clips cut still covers every dialect.
    ordered = []
    for i in range(per_dialect):
        for dialect in dialects:
            if i < len(per_dialect_clips[dialect]):
                ordered.append(per_dialect_clips[dialect][i])
    return ordered


def evaluate(transcriber: Transcriber, sample, max_clips: int | None = None,
             chunk_seconds: float = CHUNK_MAX_S) -> list[ClipResult]:
    results = []
    for n, (clip, samples) in enumerate(sample[:max_clips], 1):
        chunks = split_into_chunks(samples, max_chunk_s=chunk_seconds)
        out = transcriber.transcribe(chunks)
        wer, cer = utterance_error_rates(clip.text, out.text)
        results.append(ClipResult(
            clip.clip_ref, clip.dialect, clip.gender, round(out.audio_seconds, 2), len(chunks),
            clip.text, out.text, wer, cer, round(out.runtime_s, 2)))
        logger.info("clip %d/%d: %.0fs audio, %d chunk(s), WER %.2f CER %.2f, %.1fs",
                    n, len(sample[:max_clips]), out.audio_seconds, len(chunks), wer, cer, out.runtime_s)
    return results


def _rates(rows: list[ClipResult], fold: bool) -> dict[str, float | int]:
    r: ErrorRates = corpus_error_rates([x.reference for x in rows], [x.hypothesis for x in rows], fold)
    return {"wer": round(r.wer, 4), "cer": round(r.cer, 4), "n_clips": r.n_utterances,
            "n_ref_words": r.n_ref_words}


def summarise(results: list[ClipResult]) -> dict:
    def group(key):
        groups = defaultdict(list)
        for row in results:
            groups[key(row)].append(row)
        return {name: {"folded": _rates(rows, True), "unfolded": _rates(rows, False)}
                for name, rows in sorted(groups.items())}

    audio = sum(r.audio_seconds for r in results)
    runtime = sum(r.runtime_s for r in results)
    return {
        "overall": {"folded": _rates(results, True), "unfolded": _rates(results, False)},
        "by_dialect": group(lambda r: r.dialect),
        "by_gender": group(lambda r: r.gender),
        "total_audio_s": round(audio, 1), "total_runtime_s": round(runtime, 1),
        "real_time_factor": round(runtime / audio, 3) if audio else None,
        "multi_chunk_clips": sum(1 for r in results if r.n_chunks > 1),
        "peak_rss_mb": peak_memory_mb(),
    }


def peak_memory_mb() -> float | None:
    """Peak memory of this process in MB, or None where the platform cannot report it (Windows)."""
    try:
        import resource
    except ImportError:
        return None
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    divisor = 1024 * 1024 if sys.platform == "darwin" else 1024  # macOS reports bytes, Linux kilobytes
    return round(peak / divisor, 0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=None, help="Hugging Face model id (default: ASR_MODEL_ID)")
    parser.add_argument("--dialects", nargs="+", default=list(hf_public.DIALECTS))
    parser.add_argument("--per-dialect", type=int, default=8)
    parser.add_argument("--max-clips", type=int, default=None, help="score only the first N clips")
    parser.add_argument("--chunk-seconds", type=float, default=CHUNK_MAX_S,
                        help="maximum chunk length fed to the model (default 30)")
    parser.add_argument("--dtype", default=None, choices=["float32", "bfloat16"],
                        help="model precision (bfloat16 roughly halves memory)")
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--save-db", action="store_true", help="also store per-clip results in SQLite")
    args = parser.parse_args()

    settings = load_settings()
    setup_logging(settings.log_level, settings.secrets())
    model_id = args.model or settings.asr_model_id

    sample = build_sample(args.dialects, args.per_dialect, args.seed, args.shard_index, settings.hf_token)
    logger.info("Sample ready: %d clips, %.0f s of audio", len(sample),
                sum(len(s) for _, s in sample) / TARGET_SAMPLE_RATE)

    transcriber = WhisperTranscriber(model_id, settings.hf_token, dtype=args.dtype or settings.asr_dtype)
    load_started = time.perf_counter()
    transcriber.load()
    load_time = time.perf_counter() - load_started
    results = evaluate(transcriber, sample, args.max_clips, args.chunk_seconds)
    summary = summarise(results)

    report = {
        "model_id": model_id, "model_revision": transcriber.model_revision,
        "device": transcriber.device, "model_load_s": round(load_time, 1),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sample": {"seed": args.seed, "per_dialect": args.per_dialect, "dialects": args.dialects,
                   "shard_index": args.shard_index, "max_clips": args.max_clips,
                   "chunk_seconds": args.chunk_seconds, "dtype": args.dtype or settings.asr_dtype or "float32"},
        "data_attribution": hf_public.ATTRIBUTION,
        "normalisation": "see eval/metrics.py; 'folded' merges homophone letters, 'unfolded' does not",
        "summary": summary, "clips": [asdict(r) for r in results],
    }
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    out_path = EVAL_DIR / f"{model_id.replace('/', '__')}_{datetime.now(timezone.utc):%Y%m%dT%H%M%S}.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.save_db:
        from db import store
        with store.open_db(settings.database_path) as conn:
            for r in results:
                store.add_asr_run(conn, model_id, r.clip_ref, r.reference, r.hypothesis, r.wer, r.cer,
                                  r.runtime_s, transcriber.model_revision)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nFull report: {out_path}")


if __name__ == "__main__":
    main()
