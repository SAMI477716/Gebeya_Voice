"""WER and CER for Amharic ASR, with one documented normalisation for every system.

Normalisation (applied identically to references and hypotheses, for every model):
  1. Unicode NFKC and case folding.
  2. Ethiopic and ASCII punctuation removed (። ፣ ፤ ፥ ፦ ፧ ፡ , . ? ! : ; quotes, dashes, brackets).
  3. Optionally, homophone folding (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ). Published Amharic ASR work
     reports that this lowers measured error because the letters sound identical. Results are
     reported both with and without it.
  4. Whitespace collapsed.
Digits and number words are NOT converted: if a model writes "5" where the reference says
"አምስት", that counts as an error.

WER is word-level edit distance over whitespace-separated tokens; CER is character-level over
the normalised text (spaces included), both computed with ``jiwer``.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

import jiwer

from textnorm import fold_homophones

_PUNCT = re.compile(
    r"[።፣፤፥፦፧፡፠፨!\"#$%&'()*+,\-./:;<=>?@\[\\\]^_`{|}~«»“”‘’„‹›–—…\u200b-\u200d\ufeff]+"
)


def normalize_for_eval(text: str, fold: bool = True) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = _PUNCT.sub(" ", text)
    if fold:
        text = fold_homophones(text)
    return " ".join(text.split())


@dataclass(frozen=True)
class ErrorRates:
    wer: float
    cer: float
    n_utterances: int
    n_ref_words: int
    n_ref_chars: int


def utterance_error_rates(reference: str, hypothesis: str, fold: bool = True) -> tuple[float, float]:
    """(WER, CER) for a single utterance. The reference must not be empty after normalising."""
    ref, hyp = normalize_for_eval(reference, fold), normalize_for_eval(hypothesis, fold)
    if not ref:
        raise ValueError("The reference transcript is empty after normalisation.")
    if not hyp:
        return 1.0, 1.0
    return jiwer.wer(ref, hyp), jiwer.cer(ref, hyp)


def corpus_error_rates(references: list[str], hypotheses: list[str], fold: bool = True) -> ErrorRates:
    """Pooled (micro-averaged) error rates: total errors divided by total reference length."""
    if len(references) != len(hypotheses):
        raise ValueError("references and hypotheses must have the same length")
    refs, hyps = [], []
    for reference, hypothesis in zip(references, hypotheses):
        ref = normalize_for_eval(reference, fold)
        if ref:
            refs.append(ref)
            hyps.append(normalize_for_eval(hypothesis, fold))
    if not refs:
        raise ValueError("There are no non-empty references to score.")
    # jiwer rejects empty hypotheses; a single placeholder token counts them as full errors.
    safe_hyps = [h if h else "\u0000" for h in hyps]
    word_out = jiwer.process_words(refs, safe_hyps)
    char_out = jiwer.process_characters(refs, safe_hyps)
    n_words = sum(len(r.split()) for r in refs)
    n_chars = sum(len(r) for r in refs)
    return ErrorRates(
        wer=(word_out.substitutions + word_out.deletions + word_out.insertions) / n_words,
        cer=(char_out.substitutions + char_out.deletions + char_out.insertions) / n_chars,
        n_utterances=len(refs), n_ref_words=n_words, n_ref_chars=n_chars,
    )
