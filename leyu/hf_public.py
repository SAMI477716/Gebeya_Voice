"""Read the public Leyu Amharic speech datasets from Hugging Face.

Data: https://huggingface.co/leyu-amharic (CC BY 4.0, attribution to Leyu required).
Each dialect is a separate dataset with Parquet shards of about 500 clips. Columns:
text, audio (bytes), dialect, speaker_id, gender.

Shards are downloaded into the Hugging Face cache (outside the repository) and are never
committed. Audio is handed to the decoder as bytes in memory and is not written elsewhere.
This is NOT the Leyu API (whose endpoint and terms are not documented yet); see leyu/client.py.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

DIALECTS = ("addis-ababa", "gonder", "wello", "gojjam", "shewa")
ATTRIBUTION = "Leyu Amharic speech datasets (huggingface.co/leyu-amharic), CC BY 4.0"


@dataclass(frozen=True)
class ClipMeta:
    dialect: str
    shard: str
    row: int
    text: str
    speaker_id: str
    gender: str

    @property
    def clip_ref(self) -> str:
        """Stable reference that does not contain the speaker ID."""
        return f"{self.dialect}/{self.shard}#{self.row}"


def repo_id(dialect: str) -> str:
    if dialect not in DIALECTS:
        raise ValueError(f"Unknown dialect {dialect!r}; choose from {', '.join(DIALECTS)}")
    return f"leyu-amharic/leyu-amharic-{dialect}-dialect"


def list_shards(dialect: str, token: str | None = None) -> list[str]:
    from huggingface_hub import HfApi

    files = HfApi(token=token).list_repo_files(repo_id(dialect), repo_type="dataset")
    return sorted(f for f in files if f.startswith("data/") and f.endswith(".parquet"))


def download_shard(dialect: str, shard: str, token: str | None = None) -> Path:
    from huggingface_hub import hf_hub_download

    return Path(hf_hub_download(repo_id(dialect), shard, repo_type="dataset", token=token))


def read_metadata(dialect: str, shard: str, path: Path) -> list[ClipMeta]:
    import pyarrow.parquet as pq

    table = pq.read_table(path, columns=["text", "speaker_id", "gender"])
    rows = table.to_pylist()
    return [ClipMeta(dialect, shard, i, r["text"] or "", str(r["speaker_id"]), r["gender"] or "")
            for i, r in enumerate(rows)]


def read_audio_bytes(path: Path, rows: list[int]) -> dict[int, bytes]:
    """Encoded audio bytes (as stored by Leyu) for the requested row numbers."""
    import pyarrow.parquet as pq

    table = pq.read_table(path, columns=["audio"]).take(rows)
    return {row: cell["bytes"] for row, cell in zip(rows, table.column("audio").to_pylist())}
