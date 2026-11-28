# Gebeya Voice (ገበያ ድምፅ)

A voice-first, Amharic-first pilot for agricultural product listings. A seller speaks or types
a listing, the app proposes structured fields, **a person reviews and confirms**, and only then
is the record saved. Buyers can search confirmed listings and see price observations with
their source and date.

> Status: **Stages 1-6 complete** (foundation, database, text MVP, speech recognition, Telegram bot,
> Mini App screens and the Streamlit dashboard). Testing with real speakers and the demo come next.
> To run the bot see [`docs/telegram_setup.md`](docs/telegram_setup.md).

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
| `bot/` | Telegram bot (Aiogram): menu, selling, browsing, voice |
| `miniapp/` | Mini App server: JSON API, Telegram sign-in check, the screens (`static/`) |
| `app/` | Streamlit dashboard (overview, listings, prices, speech evaluation) |
| `eval/` | WER/CER evaluation |
| `leyu/` | Access to the public Leyu datasets on Hugging Face (for evaluation) |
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
python -m scripts.text_cli --demo    # try the text workflow in the terminal (no Telegram needed)
```

### Trying the text workflow

`python -m scripts.text_cli --demo` lets you type a listing (for example
`I have 20 quintals of maize for sale in Hawassa.` or `ነጭ ጤፍ 5 ኩንታል አዳማ ገበያ 9500 ብር`),
review the proposed fields, correct them, confirm, then search for the listing and ask for prices.

### How the text MVP is organised

| File | Role |
|---|---|
| `textnorm.py` | Folds Amharic spelling variants (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ) so matching is consistent |
| `asr/lexicon.py` | Units, price words and Amharic number words (`ሃያ አምስት` = 25) |
| `asr/extract_fields.py` | Proposes crop, quantity, unit, market, price, date. Unstated = missing; unclear = uncertain with choices |
| `services/drafts.py` | Draft, review, correct, confirm or cancel. The only path to a published listing |
| `services/listings.py` | Product discovery with honest "not recorded" answers |
| `services/prices.py` | Price lookup with source, date and stale labelling; reviewed price entry for enumerators |
| `services/display.py` | Bilingual wording shared by every frontend |

### Dashboard (Stage 6)

```bash
streamlit run app/main.py            # opens on http://127.0.0.1:8743 (this computer only)
```

Pages: **Overview** (counts, draft-to-confirmation funnel), **Listings** (seller asking prices, demo
labelled), **Market prices** (recorded observations with source and date, outdated ones labelled;
record a new price, then confirm or reject it: nothing is shown to buyers until confirmed) and
**Speech evaluation** (results from `eval/run_asr_eval`, with the caveat about what they measure).
It reads the same database as the bot (`DATABASE_PATH`). Set `DASHBOARD_PASSWORD` in `.env` to
require a password. It does not show Telegram IDs or transcripts.

### Speech recognition (Stage 4)

`services/voice.py` turns a voice note into a draft: ffmpeg decode, chunk (`audio/preprocess.py`),
transcribe (`asr/transcribe.py`), then the same draft, review and confirm path as typed text.
Audio is processed in memory, is not stored and is never sent to a third-party service; only the
transcript is kept in the draft.

```bash
# Benchmark a model on unseen Leyu clips (downloads about 170 MB per dialect and the model)
python -m eval.run_asr_eval --model BuzzASR/amharic --per-dialect 10 --max-clips 15 --dtype bfloat16
python -m eval.review_sheet data/eval/<result>.json    # sheet for a fluent Amharic reviewer
```

Results and limits are in [`docs/asr_evaluation.md`](docs/asr_evaluation.md). In short: the
small model scored about 86% WER on unseen speech, BuzzASR about 53% (24% CER), so **BuzzASR in
bfloat16 is the default** (`ASR_MODEL_ID` and `ASR_DTYPE` in `.env`; about 4 GB of RAM). Neither has
been tested on short market-style sentences yet.

**Needs a fluent Amharic reviewer:** the number words, unit spellings and every Amharic message
were written by an AI assistant and have not been verified by a native speaker.

## Roadmap

1. Foundation (done) 2. Database (done) 3. Text MVP (done) 4. Speech recognition (done) 5. Telegram bot + Mini App API (done)
6. Mini App screens + Streamlit dashboard (done) 7. Testing and evaluation 8. Demo

## Data and models (licence table, to be completed as resources are used)

| Resource | Source | Licence | Use |
|---|---|---|---|
| Leyu Amharic datasets | huggingface.co/leyu-amharic | CC BY 4.0 | ASR evaluation only; credit to Leyu |
| chappM/whisper-amharic-small-v2 | Hugging Face | OpenRAIL | Evaluated; too inaccurate (about 86% WER) |
| BuzzASR/amharic | Hugging Face | MIT | Evaluated; recommended voice model (about 53% WER) |

Datasets and model weights are downloaded at runtime and are never committed.

## AI tools disclosure

Built with Cursor (AI coding assistant). The project owner decided the product scope, the stack,
the Mini App addition, the pilot crops and markets, and the review and confirmation rules.

## Licence

Code: Apache License 2.0 (see `LICENSE`). Leyu data keeps its own licence and requires attribution to Leyu.
