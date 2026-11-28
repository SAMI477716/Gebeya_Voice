# Gebeya Voice (ገበያ ድምፅ)

A voice-first, Amharic-first pilot for agricultural product listings. A seller speaks or types
a listing, the app proposes structured fields, **a person reviews and confirms**, and only then
is the record saved. Buyers can search confirmed listings and see price observations with
their source and date.

> Status: **Stages 1-2 complete** (foundation and database). Services, ASR, Telegram bot,
> Mini App and dashboard are built in later stages (see the roadmap).

## Principles

- Speech recognition and extraction are only *proposals*. Nothing is saved or published without explicit confirmation.
- Missing values (price, date, location) are never invented.
- Seller **asking prices** and **observed market prices** are stored and shown separately.
- Price observations always show source and date. Old observations are never presented as live.
- Demo prices are labelled as demo data. They are not official.

## Architecture

Three frontends, one shared backend:

```
Telegram bot (Aiogram 3)   Telegram Mini App (aiohttp + static page)   Streamlit dashboard
              \                       |                                  /
               +------------- services/ (shared business logic) --------+
                    drafts, listings, prices, search
                         |                          |
              audio/preprocess -> asr/transcribe -> asr/extract_fields
                         |
                  db/store.py (sqlite3) -> data/gebeya.db
```

The Mini App was added to the original design by the project owner (the TRD did not
specify one). It reuses the same services and verifies Telegram `initData` on the server.

## Project layout

| Path | Purpose |
|---|---|
| `config.py`, `logging_config.py` | Settings from environment variables; logging with secret redaction |
| `db/` | SQLite schema and data access |
| `services/` | Business logic shared by all frontends |
| `audio/` | Convert audio to 16 kHz mono WAV and chunk it |
| `asr/` | Speech recognition and field extraction |
| `bot/` | Telegram bot |
| `miniapp/` | Mini App server and static page |
| `app/` | Streamlit dashboard |
| `eval/` | WER/CER evaluation |
| `leyu/` | Optional Leyu / Hugging Face dataset access |
| `tests/` | pytest tests |
| `docs/` | Source-of-truth project documents |
| `scripts/check_env.py` | Environment check |

## Setup

Requires Python 3.11 to 3.13 and a terminal opened in the project folder.

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# Speech-recognition stack (large download, CPU build of PyTorch):
pip install -r requirements-asr.txt --extra-index-url https://download.pytorch.org/whl/cpu

cp .env.example .env                 # then edit .env; never commit it
python scripts/check_env.py          # verifies Python, packages, ffmpeg and config
python -m pytest                     # runs the tests

python -m db.seed --demo             # create data/gebeya.db with crops, markets and labelled demo data
```

## Roadmap

1. Foundation (done) 2. Database (done) 3. Text MVP 4. Speech recognition 5. Telegram bot + Mini App API
6. Mini App page 7. Streamlit dashboard 8. Testing and evaluation 9. Demo

## Data and models (licence table, to be completed as resources are used)

| Resource | Source | Licence | Use |
|---|---|---|---|
| Leyu Amharic datasets | huggingface.co/leyu-amharic | CC BY 4.0 (check each card) | ASR evaluation; credit to Leyu |
| chappM/whisper-amharic-small-v2 | Hugging Face | OpenRAIL | ASR candidate |
| BuzzASR/amharic | Hugging Face | MIT | ASR candidate |

Datasets and model weights are downloaded at runtime and are never committed.

## AI tools disclosure

Built with Cursor (AI coding assistant). The project owner decided the product scope, the stack,
the Mini App addition, the pilot crops and markets, and the review and confirmation rules.

## Licence

Code: Apache License 2.0 (see `LICENSE`). Leyu data keeps its own licence and requires attribution to Leyu.
