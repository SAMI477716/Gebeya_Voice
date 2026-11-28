"""Choose a fair, reproducible evaluation sample from clip metadata.

Rules (from the hackathon guide's measurement advice):
  * No repeated transcripts: the same sentence appears under different speakers in the Leyu
    data, so duplicates are removed (after normalisation), including across dialects.
  * Speaker diversity: at most ``max_per_speaker`` clips per speaker.
  * Gender balance where the data allows it.
  * Fixed random seed, so every model is scored on exactly the same clips.
"""

from __future__ import annotations

import random
from collections.abc import Iterable

from eval.metrics import normalize_for_eval
from leyu.hf_public import ClipMeta


def select_clips(
    candidates: Iterable[ClipMeta],
    n: int,
    seed: int = 13,
    max_per_speaker: int = 1,
    min_chars: int = 40,
    max_chars: int = 600,
    seen_texts: set[str] | None = None,
) -> list[ClipMeta]:
    """Pick up to ``n`` clips. ``seen_texts`` is updated so callers can dedupe across calls."""
    seen = seen_texts if seen_texts is not None else set()
    rng = random.Random(seed)
    pool = [c for c in candidates if min_chars <= len(c.text.strip()) <= max_chars]
    rng.shuffle(pool)
    by_gender: dict[str, list[ClipMeta]] = {}
    for clip in pool:
        by_gender.setdefault(clip.gender or "unknown", []).append(clip)
    order = sorted(by_gender)  # deterministic alternation between genders

    chosen: list[ClipMeta] = []
    per_speaker: dict[str, int] = {}
    cursors = {g: 0 for g in order}
    turn = 0
    while len(chosen) < n and any(cursors[g] < len(by_gender[g]) for g in order):
        gender = order[turn % len(order)]
        turn += 1
        while cursors[gender] < len(by_gender[gender]):
            clip = by_gender[gender][cursors[gender]]
            cursors[gender] += 1
            key = normalize_for_eval(clip.text)
            if key in seen or per_speaker.get(clip.speaker_id, 0) >= max_per_speaker:
                continue
            seen.add(key)
            per_speaker[clip.speaker_id] = per_speaker.get(clip.speaker_id, 0) + 1
            chosen.append(clip)
            break
    return chosen
