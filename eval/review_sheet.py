"""Build a review sheet for a fluent Amharic speaker from an evaluation result.

    python -m eval.review_sheet data/eval/<result>.json --count 8

The sheet lists the reference text beside the model output with empty rating boxes. It is
written next to the result file (data/eval/ is git-ignored, so the Leyu text is not committed).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def build_sheet(report: dict, count: int) -> str:
    clips = report["clips"]
    step = max(1, len(clips) // count)
    picked = clips[::step][:count]
    lines = [
        f"# ASR review sheet: {report['model_id']}",
        "",
        f"Revision `{report.get('model_revision')}`. Text source: {report.get('data_attribution', 'Leyu')}.",
        "",
        "For each item rate the model output: 1 unusable, 2 meaning partly kept, 3 meaning kept"
        " with small errors, 4 correct. Note any wrong crop names, numbers or place names.",
        "",
    ]
    for n, clip in enumerate(picked, 1):
        lines += [
            f"## {n}. {clip['dialect']} ({clip['audio_seconds']} s, WER {clip['wer']:.2f})",
            "",
            f"- Reference: {clip['reference']}",
            f"- Model output: {clip['hypothesis']}",
            "- Rating (1-4): ",
            "- Notes: ",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("result", type=Path)
    parser.add_argument("--count", type=int, default=8)
    args = parser.parse_args()
    report = json.loads(args.result.read_text(encoding="utf-8"))
    out = args.result.with_suffix(".review.md")
    out.write_text(build_sheet(report, args.count), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
