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

## Technology at a glance

There is no separate website. It is a Telegram bot plus a small web page that opens inside
Telegram, served by one Python program.

**Frontend (what users see)**

| Part | Technology |
|---|---|
| Telegram bot | Aiogram 3 (menus, buttons, voice messages), Amharic first with English alongside |
| Mini App | Plain HTML, CSS and JavaScript (no framework, no external libraries). Five screens: Sell, Review and confirm, Find, Prices, My listings. Voice is recorded with the browser's `MediaRecorder` |
| Operator dashboard | Streamlit. Runs on this computer only (port 8743) |

**Backend (what does the work)**

| Part | Technology |
|---|---|
| Language | Python 3.11 to 3.13 |
| Mini App server and JSON API | aiohttp. Every request is checked against Telegram's signature (`initData`) |
| Business rules | `services/`, shared by the bot, the Mini App and the dashboard, so the rules are identical everywhere. A listing is only created after the seller confirms |
| Database | SQLite, one file (`data/gebeya.db`) |
| Audio | ffmpeg (bundled through `imageio-ffmpeg`) converts recordings to 16 kHz mono before recognition |

**Speech recognition and field extraction**

- **Speech model:** [`BuzzASR/amharic`](https://huggingface.co/BuzzASR/amharic) (MIT licence), a Whisper-based
  Amharic model. It runs on the CPU in bfloat16 and needs about 4 GB of RAM (about 6.4 GB while loading).
  It scored about **53% word error rate** on unseen test audio, so output is always only a proposal that a
  person must confirm. `chappM/whisper-amharic-small-v2` was also tested (about 86% WER) and rejected.
- **Field extraction (crop, quantity, unit, market, price, date):** not an AI model. It is rule-based code
  with Amharic number words, unit names and spelling folding. It is predictable and never invents a missing value.
- **No chat or language model** is used in the running app.

**Data**

- **Leyu Amharic speech datasets** (huggingface.co/leyu-amharic, CC BY 4.0) are used **only to measure speech
  recognition accuracy** (15 to 50 clips from five dialects). Nothing is trained on them and no audio is stored.
- **Demo listings and prices** (teff, maize, onion and coffee in five markets) and the crop and market spellings
  are illustrative, written by the AI assistant, labelled DEMO and not real prices. A native speaker should check them.

**Where it runs**

Nothing is deployed to a hosting service yet. For the demo it runs as a background process on a Cursor cloud
machine (or on your own computer). The bot connects out to Telegram, so it needs no public address. The Mini App
needs HTTPS, so a free Cloudflare quick tunnel (`cloudflared`) exposes it. Quick-tunnel addresses are random and
change whenever the tunnel is restarted, so they are for demos only. See [Deploying publicly](#deploying-publicly).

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

## Getting the code on your computer

The repository is private and hosted on Cursor's Origin: https://cursor.com/codebase/biniyamfisseha/gebeya-voice
(visibility can be changed in settings on that page). Clone it with the Origin CLI
([docs](https://cursor.com/docs/origin/cli)). Use the command that matches your system.

**Windows (PowerShell, not WSL).** The `sh` installer does not work in PowerShell; use this one:

```powershell
irm https://downloads.cursor.com/origin/install.ps1 | iex
# close the terminal and open a new one, then:
origin --version
origin auth login        # opens a browser; sign in with your Cursor account
cd "C:\path\to\where\you\keep\projects"
origin repo clone biniyamfisseha/gebeya-voice
```

**macOS, Linux, or Windows with WSL:**

```bash
curl -fsSL https://downloads.cursor.com/origin/install.sh | sh
origin auth login        # also sets up git credentials
origin repo clone biniyamfisseha/gebeya-voice
```

If `origin` is not found after installing on macOS/Linux/WSL, put `~/.local/bin` on your PATH:

```bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc    # zsh: use ~/.zshrc
source ~/.bashrc
```

Then open the new `gebeya-voice` folder in Cursor (File, Open Folder) and use its terminal (Ctrl+`).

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

**Windows PowerShell equivalents** for the first lines above:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1           # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
copy .env.example .env
```

Put your Telegram bot token (from @BotFather) in `.env` as `TELEGRAM_BOT_TOKEN` and a Hugging Face token as
`HF_TOKEN`. `.env` is git-ignored: never commit it, and never paste tokens into chat, issues or code. If a token
is ever exposed, revoke it (`/revoke` in @BotFather; Settings, Access Tokens on huggingface.co).

### Running the Telegram bot and Mini App

```bash
python -m db.seed --demo     # first time only
python -m bot                # bot (long polling) and the Mini App server on 127.0.0.1:8742
```

For the Mini App button to work, start a tunnel (`cloudflared tunnel --url http://127.0.0.1:8742`), set
`MINIAPP_PUBLIC_URL` in `.env` to the printed `https://...` address and restart the bot. Telegram buttons remember the
address they were created with, so after the address changes send `/app` again and tap the new button (the menu
button may need the chat to be reopened). Restrict who can submit with `DEMO_ALLOWED_TELEGRAM_IDS`. The first voice
message is slow while the speech model loads. Full steps: [`docs/telegram_setup.md`](docs/telegram_setup.md).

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

## Deploying publicly

Any public host must provide: a process that keeps running (the bot waits for Telegram all day), about 6 to 8 GB of
RAM for the speech model, a **persistent disk** (the database is a file, so without one, listings vanish on restart),
a **fixed HTTPS address** for the Mini App, and secrets as environment variables.

| Option | Good | Bad |
|---|---|---|
| **Small VPS with 8 GB RAM** (Hetzner, DigitalOcean, Contabo, Oracle Cloud free tier) with Docker or systemd and Caddy for HTTPS. **Recommended** beyond a demo | Full control, stable address, persistent disk, cheapest for 8 GB | You manage the server; some providers need card verification |
| **Container platform** (Railway, Render, Fly.io) | Handles HTTPS and restarts | A persistent disk and 8 GB RAM cost more; most deploy from GitHub, so the repo would need mirroring there |
| **Hugging Face Spaces (Docker)** | Free CPU tier with plenty of RAM, stable `hf.space` address, good for a hackathon demo | Free Spaces sleep when idle and lose the disk on restart unless storage is paid for |
| **Your own computer** with a Cloudflare named tunnel | Free | Only works while the computer is on and online |
| **Vercel, Netlify, other serverless hosts** | | **Not suitable:** they run short functions, not an always-on bot with a model and a local database |

Prices and free-tier terms change, so check each provider's current terms. Host the speech model yourself: do not
send private user audio to a third-party speech service. Before going public also: turn on the submission allowlist,
back up the SQLite file on a schedule, and use fresh tokens. A Dockerfile and a deployment guide are not written yet.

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
