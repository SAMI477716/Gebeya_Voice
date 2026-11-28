# Amharic speech recognition: evaluation (Stage 4)

All numbers below were measured on a cloud CPU VM (4 cores, no GPU), not on the project
owner's laptop. They are a first benchmark, not a final claim. Stage 7 repeats this on the
target laptop and adds market-style recordings.

## What was tested

| Item | Detail |
|---|---|
| Test audio | Public Leyu Amharic speech datasets (CC BY 4.0, credit: Leyu), five dialects: Addis Ababa, Gojjam, Gonder, Shewa, Wello |
| Why it is a fair test | Neither candidate model lists Leyu among its training data, so the clips are unseen |
| Sampling | First shard of each dialect, one clip per speaker, 40-600 characters, duplicate transcripts removed, alternating gender, fixed seed 13. Command: `python -m eval.run_asr_eval --per-dialect 10` |
| Preprocessing | Our own pipeline: ffmpeg decode to 16 kHz mono, cut into chunks of at most 30 s at the quietest moment, transcripts joined in order |
| Scoring | WER and CER pooled over all clips (`eval/metrics.py`). Punctuation is removed and case is ignored. "Folded" additionally merges Amharic homophone letters (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ) in both texts, because the references themselves spell the same word in different ways. "Unfolded" is the strict number. The same rules are applied to every model |
| Models | `chappM/whisper-amharic-small-v2` (about 240M parameters, OpenRAIL) and `BuzzASR/amharic` (about 1.5B parameters, MIT, revision `3002b3f5`) |
| Not evaluated | Meta MMS (non-commercial licence). Omnilingual ASR was not found under the expected name and would be a heavy new dependency, so it needs your approval first |

## Results

The large model was run on the first 15 clips of the sample (three per dialect, interleaved).
The small model was run on all 50 and, for a like-for-like comparison, is also reported on the
same 15.

| Model | Clips | Chunk | Precision | WER (folded) | WER (strict) | CER (folded) | Speed (processing time / audio time) |
|---|---|---|---|---|---|---|---|
| chappM small | 50 | 30 s | fp32 | 85.6% | 86.2% | 54.2% | 0.32 |
| chappM small | same 15 | 30 s | fp32 | 82.6% | | 52.2% | |
| chappM small | same 15 | 10 s | fp32 | 84.7% | | 40.8% | 0.46 |
| BuzzASR | same 15 | 30 s | fp32 | **53.0%** | 53.8% | **24.4%** | 0.42 |
| BuzzASR | same 15 | 10 s | fp32 | 54.0% | | 24.6% | 0.73 |
| BuzzASR | same 15 | 30 s | bfloat16 | 53.4% | 54.1% | 24.5% | **0.18** |

Memory of BuzzASR measured on its own (loading plus one 29 s clip): about 6.9 GB in fp32 (9.4 GB
peak while loading) and about 3.8 GB in bfloat16 (6.4 GB peak while loading). The small model
used about 2.5 GB in the full evaluation process.

### Breakdown

chappM small, 50 clips (10 per dialect, 25 female and 25 male speakers), folded WER:
Addis Ababa 84.4%, Gojjam 87.5%, Gonder 86.3%, Shewa 83.1%, Wello 87.7%. Female speakers 88.1%,
male speakers 82.8%.

BuzzASR, 15 clips (3 per dialect, 10 female and 5 male speakers), folded WER: Addis Ababa 51.4%,
Gojjam 42.0%, Gonder 57.6%, Shewa 66.1%, Wello 48.0%. Female 55.6%, male 47.1%.

With 3 clips per dialect these breakdowns show no reliable dialect or gender effect. They only
show the evaluation machinery works.

## What this means

- The small model is not good enough for the voice feature on this kind of speech. Its short
  clips are sometimes nearly right, but long ones are often unreadable.
- BuzzASR is much better (about 53% WER and 24% CER) and its output is mostly readable Amharic.
  It still drops or changes words, so the review and confirmation step stays essential.
- bfloat16 gave the same accuracy as fp32 on these clips and was faster on this CPU, with about
  half the memory. Speed in bfloat16 depends on the CPU, so test it on the target laptop.
- Shorter chunks (10 s) did not help either model enough to justify the extra time.
- Recommendation: use BuzzASR in bfloat16 as the voice model, and keep text entry as a
  fallback. This is not applied yet; `ASR_MODEL_ID` still defaults to the small model until the
  project owner decides.

## Limits of this evaluation

- The clips are long, formal read prose. They are not short market sentences with crop names,
  quantities, prices and places, which is what the app needs. Real accuracy on those can be
  better or worse. Native-recorded market sentences are needed for Stage 7.
- Small samples (15 and 50 clips). Treat differences of a few points as noise.
- BuzzASR's own published figures are very low on some benchmarks, which may reflect overlap with
  its training data. The unseen-data result here (about 53%) is the one to trust.
- WER is harsh for Amharic because of spelling variants and unspaced compounds; CER is a useful
  second view.
- **Human review still required:** the hackathon guide asks a fluent Amharic speaker to read at
  least five outputs. Generate a sheet with
  `python -m eval.review_sheet data/eval/<result>.json --count 8` and have it rated. This has not
  been done.

## Attribution and licences

Test audio and text: Leyu Amharic speech datasets, CC BY 4.0, credit to Leyu (huggingface.co/leyu-amharic).
Clips are decoded in memory for scoring. Audio and transcripts are not committed. Models are
downloaded at runtime and are not committed: chappM small (OpenRAIL, check its use restrictions)
and BuzzASR (MIT).
