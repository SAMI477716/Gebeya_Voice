# Gebeya Voice (ገበያ ድምፅ)

[![Licence: Apache-2.0](https://img.shields.io/badge/licence-Apache--2.0-blue.svg)](LICENSE)
![Python 3.11 to 3.13](https://img.shields.io/badge/python-3.11%20to%203.13-3776ab.svg)
![Status: pilot](https://img.shields.io/badge/status-pilot%20with%20demo%20data-orange.svg)
![Language: Amharic first](https://img.shields.io/badge/language-Amharic%20%2B%20English-green.svg)

**A voice-first, Amharic-first assistant for agricultural product listings in Ethiopia.** A seller speaks or types a
listing in a Telegram bot, the app proposes the details (crop, quantity, market, price), **a person reviews and confirms**,
and only then is it saved. Buyers search confirmed listings and see recorded market prices with their source and date.

Built for the Open Source for Africa Hackathon. Open source under Apache-2.0. Status: a working pilot with **demo data**;
please read [Limitations](#limitations) before relying on any figure.

## Live demo

| What | Where | Notes |
|---|---|---|
| **Website** (Amharic and English) | <https://gebeya-voice.vercel.app/> | Public landing page on Vercel: QR code, how-to guide, screenshots. Opens the bot |
| **Telegram bot** (start here) | [@GebeyaVoiceBot](https://t.me/GebeyaVoiceBot) | The product itself. Send `/start`. The **Mini App** opens from the bot's button |
| **Operator dashboard** | <https://gebeyavoice-dashboard.streamlit.app/> | Streamlit app on Streamlit Community Cloud. Password protected; fully labelled demo data |
| **Source code** | <https://github.com/SAMI477716/Gebeya_Voice> | Apache-2.0 |

The bot and the Mini App answer only while the demo server is running; the website and the dashboard are hosted
separately. The Mini App is launched from the bot (it is served by the bot's own server, not by Vercel). See
[Deployment status](#deployment-status) and the plain-language [app overview](docs/APP_OVERVIEW.md).

## Contents

1. [Quick start: try the live demo](#quick-start-try-the-live-demo)
2. [Screenshots](#screenshots)
3. [Features](#features)
4. [Design principles](#design-principles)
5. [How to use the Mini App](#how-to-use-the-mini-app)
6. [Architecture](#architecture)
7. [Technology](#technology)
8. [Limitations](#limitations)
9. [Run it locally](#run-it-locally)
10. [Developer notes](#developer-notes)
11. [Deployment status](#deployment-status) and [hosting options](#hosting-options)
12. [Repository layout](#repository-layout) and [documentation](#documentation)
13. [Roadmap](#roadmap), [contributing](#contributing), [licences](#data-models-and-licences)

## Quick start: try the live demo

No installation is needed.

1. **Open the bot.** Go to <https://gebeya-voice.vercel.app/> and scan the QR code, or open
   [@GebeyaVoiceBot](https://t.me/GebeyaVoiceBot) in Telegram, and send `/start`.
2. **Sell something.** Tap **ምርት ለመሸጥ · Sell**, then type or speak, for example `20 quintal maize in Adama 3800 birr`.
   Check the proposed details and press **Confirm**. Nothing is saved before that.
3. **Look around.** Use **Find** and **Prices**, or tap the **Mini App** button (`/app`) for the full-screen version
   with crop photos.
4. **See the operator view.** Open the [dashboard](https://gebeyavoice-dashboard.streamlit.app/) and sign in with the
   password the project owner gave you. Its data is a separate demo copy and does not include what you just entered
   in the bot.

If the bot or Mini App does not respond, the demo server is offline; try again later. If the Mini App says "failed to
load", send `/app` again and tap the new button. To run everything yourself, see [Run it locally](#run-it-locally).

## Screenshots

| Mini App: home | Review before saving | Recorded prices |
|---|---|---|
| ![Mini App home](docs/screenshots/miniapp-home.png) | ![Review screen](docs/screenshots/miniapp-review.png) | ![Prices screen](docs/screenshots/miniapp-prices.png) |

| Mini App: find products | Dashboard: overview | Dashboard: speech evaluation |
|---|---|---|
| ![Find screen](docs/screenshots/miniapp-find.png) | ![Dashboard overview](docs/screenshots/dashboard-overview.png) | ![Speech evaluation](docs/screenshots/dashboard-speech.png) |

Screenshots show demo data only. Crop photos are AI-generated illustrations, not photographs of real stock.

## Features

1. **Sell by voice or text.** Speech recognition and rule-based extraction propose the fields. Missing values stay
   missing; unclear ones are flagged with choices.
2. **Review and confirm.** The seller sees what was heard, corrects any field, and must explicitly confirm. Only then
   does a listing exist.
3. **Find products** by crop and market among confirmed, published listings.
4. **Price information** from recorded observations, always with source, date, market and unit, labelled outdated when
   old, never described as live, and kept separate from sellers' asking prices.
5. **Three ways in:** the bot's chat menu, a full-screen Telegram Mini App, and a slash-command menu (`/start`, `/sell`,
   `/find`, `/price`, `/mylistings`, `/app`) in English and Amharic.
6. **Operator dashboard** (Streamlit) to review counts, listings, prices and speech-recognition results, record and
   confirm price observations, and export CSV.

Out of scope for this pilot: notifications, alerts, other languages, buyer-seller chat and payments.

## Design principles

- Speech recognition and extraction are only *proposals*. Nothing is saved or published without explicit confirmation.
- Missing values (price, date, location) are never invented.
- Seller **asking prices** and **observed market prices** are stored and shown separately.
- Price observations always show source and date. Old observations are never presented as live.
- Demo prices are labelled as demo data. They are not official.
- Audio is processed in memory, never stored and never sent to a third-party service.

## How to use the Mini App

1. **Open it.** In Telegram open [@GebeyaVoiceBot](https://t.me/GebeyaVoiceBot), send `/start` (or `/app`) and tap the
   **Mini App** button, or use the menu button next to the message box. On Telegram 8.0 or newer it opens full screen.
2. **Sell (ሽጥ).** Choose **Voice (በድምፅ)**, tap the microphone, speak, tap again to stop and press **Use this voice
   note**. Or choose **Text (በጽሑፍ)** and type, for example `20 quintal maize in Adama 3800 birr`.
3. **Review (አረጋግጥ).** Check what the app heard and every field, fix mistakes, tick the box and press **Confirm and
   save (አረጋግጥና አስቀምጥ)**. Nothing is saved before that.
4. **Find (ፈልግ).** Pick a crop by its photo (or from the home screen), search by text or voice, and choose a market.
5. **Prices (ዋጋ).** Choose a crop and optionally a market. Each price shows its source and date and is marked
   *Outdated* when old. Demo prices are labelled DEMO and are never live prices.
6. **Mine (የእኔ).** See your own listings and withdraw one if needed.

If it says "failed to load" or "couldn't connect", the demo server is offline or its public address changed. Wait a
moment, send `/app` to the bot again and tap the **new** button (old buttons keep the old address). Crop photos are
AI-generated illustrations, not photos of real stock.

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

A listing can only be created by `services/drafts.confirm_draft`, after the user confirms. The Mini App reuses the same
services and verifies Telegram's signed `initData` on the server. The full flow, component responsibilities and the
reason for each hosting choice are in [`docs/APP_OVERVIEW.md`](docs/APP_OVERVIEW.md).

## Technology

The product is a Telegram bot plus a small web page (the Mini App) that opens inside Telegram, both served by one
Python program. A static website and an operator dashboard are deployed separately (see [Deployment status](#deployment-status)).

**Frontend (what users see)**

| Part | Technology |
|---|---|
| Telegram bot | Aiogram 3 (menus, buttons, voice messages), Amharic first with English alongside |
| Mini App | Plain HTML, CSS and JavaScript (no framework, no external libraries). Five screens: Sell, Review and confirm, Find, Prices, My listings. Voice is recorded with the browser's `MediaRecorder` |
| Operator dashboard | Streamlit. Locally on `127.0.0.1:8743`; also deployed on Streamlit Community Cloud |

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

## Limitations

- **Speech accuracy is limited.** The default model ([BuzzASR/amharic](https://huggingface.co/BuzzASR/amharic)) scored about
  **53% word error rate** (24% character error rate) on unseen, long, formal read speech from public datasets. Short market
  sentences have **not** been measured yet. This is why every listing needs human confirmation. Details:
  [`docs/asr_evaluation.md`](docs/asr_evaluation.md).
- **Amharic wording is unreviewed.** All Amharic text, number words and unit spellings were written by an AI assistant and
  have not been checked by a native speaker.
- **Demo data.** The listings and prices are illustrative, labelled DEMO, and not official. No real market data is included.
- **Limited testing.** Over 350 automated tests cover the logic, the web API, the bot flows (with a simulated Telegram)
  and the dashboard. Manual testing in Telegram was done by the project owner only. There has been no user study with
  sellers or buyers.
- **Platforms.** Developed and tested on Linux. Reviewed for Windows but not fully run there (see [Windows notes](#windows-notes)).
- **Hosting.** There is no production deployment. The bot and Mini App run from a single demo machine and can be offline;
  the hosted dashboard has its own demo database and is not connected to the bot's data.

## Run it locally

You need **Python 3.11 to 3.13** and **git**. Check with `python --version` (on macOS and Linux, `python3 --version`).
Several steps need no tokens at all.

### Get the code

```bash
git clone https://github.com/SAMI477716/Gebeya_Voice.git
cd Gebeya_Voice
```

### Install

macOS / Linux / WSL:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-asr.txt --extra-index-url https://download.pytorch.org/whl/cpu   # speech model; large download
cp .env.example .env
```

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1           # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
pip install -r requirements-asr.txt --extra-index-url https://download.pytorch.org/whl/cpu
copy .env.example .env
```

### Configuration

Copy `.env.example` to `.env` and fill in only what you need. **Never commit `.env`**; it is ignored by git.

| Variable | Needed for | Meaning |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Bot and Mini App | Token from @BotFather |
| `HF_TOKEN` | Speech model download | Hugging Face read token (public models also work without it) |
| `MINIAPP_PUBLIC_URL` | Mini App in Telegram | Public HTTPS address of the Mini App server (for example from a tunnel) |
| `MINIAPP_HOST`, `MINIAPP_PORT` | Optional | Where the Mini App server listens (default `127.0.0.1:8742`) |
| `ASR_MODEL_ID`, `ASR_DTYPE` | Optional | Speech model and precision (default `BuzzASR/amharic`, `bfloat16`) |
| `DASHBOARD_PASSWORD` | Dashboard | Password for the operator dashboard. Always set one before exposing it |
| `DASHBOARD_SEED_DEMO` | Hosted dashboard | `1` fills an empty database with the labelled demo data on first start |
| `DATABASE_PATH` | Optional | SQLite file (default `data/gebeya.db`) |
| `DEMO_ALLOWED_TELEGRAM_IDS` | Optional | Comma-separated Telegram IDs allowed to submit listings; empty means anyone |
| `PRICE_STALE_AFTER_DAYS` | Optional | Age after which a price is shown as outdated (default 14) |
| `LOG_LEVEL` | Optional | `INFO` by default |

### Try it without any tokens

These need no Telegram bot and no internet account. Run them first to confirm the install works.

```bash
python scripts/check_env.py          # reports what is installed and configured; ends with "RESULT: ready"
python -m db.seed --demo             # creates the database with crops, markets and labelled DEMO data
python -m scripts.text_cli --demo    # type a listing in the terminal, review it, confirm it, search for it
python -m scripts.dashboard          # dashboard at http://127.0.0.1:8743 (stop with Ctrl+C)
python -m scripts.dev_miniapp --fake-voice   # Mini App screens in a browser at http://127.0.0.1:8750
python -m pytest                     # run the tests
```

`--fake-voice` replaces speech recognition with a fixed sentence so the voice screens can be tried without
loading the model. Leave it out to use the real model. The browser preview uses a throwaway database and a
made-up user, so nothing real is touched.

### Run the Telegram bot

1. In Telegram, message **@BotFather**, send `/newbot`, and copy the token it gives you.
2. Create a read token at huggingface.co (Settings, Access Tokens).
3. Open `.env` in a text editor and fill in these two lines (no quotes, no spaces):

   ```
   TELEGRAM_BOT_TOKEN=123456:your-token-from-botfather
   HF_TOKEN=hf_your_token
   ```

   Optional: `DEMO_ALLOWED_TELEGRAM_IDS=` followed by your numeric Telegram ID (get it from @userinfobot) so only
   you can submit listings. Leave `ASR_MODEL_ID` and `ASR_DTYPE` as they are; if voice feels slow on your CPU,
   try `ASR_DTYPE=float32`.
4. Start it:

   ```bash
   python -m db.seed --demo     # skip if you already did this
   python -m bot
   ```

   You should see `Bot @yourbot is running`. Keep this terminal open: closing it stops the bot.
5. In Telegram open your bot and send `/start`. Tap **Sell**, type `20 quintal maize in Adama 3800 birr`, review
   the details, press **Confirm**, then try **Find** and **Prices**. For voice, tap **Sell** and send a voice
   message. The first one is slow because the speech model is loading.

### Open the Mini App inside Telegram (optional)

The Mini App needs an HTTPS address. In a **second terminal**:

```bash
cloudflared tunnel --url http://127.0.0.1:8742      # install cloudflared first: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/
```

Copy the printed `https://....trycloudflare.com` address into `.env` as `MINIAPP_PUBLIC_URL=...`, then stop the bot
(Ctrl+C) and start it again with `python -m bot`. Send `/app` to the bot and tap **Open**. The address changes
every time the tunnel restarts; when it does, update `.env`, restart the bot and send `/app` again (old buttons
keep the old address).

The bot registers its `/` command menu (`/start`, `/sell`, `/find`, `/price`, `/mylistings`, `/app`, ...) at startup, with an
Amharic variant. For a bigger Mini App launch, optionally open BotFather, choose your bot, **Bot Settings, Configure
Mini App** and set the launch mode to full size; the app also requests fullscreen itself when Telegram supports it.

### Dashboard

```bash
python -m scripts.dashboard          # http://127.0.0.1:8743, this computer only (stop with Ctrl+C)
```

Pages: **Overview** (counts, draft-to-confirmation funnel, latest listings), **Listings** (seller asking prices, demo
labelled, search and CSV export), **Market prices** (recorded observations with source and date, outdated ones labelled;
record a new price, then confirm or reject it: nothing is shown to buyers until confirmed) and **Speech evaluation**
(results from `eval/run_asr_eval`, with the caveat about what they measure). It reads the same database as the bot
(`DATABASE_PATH`) and does not show Telegram IDs or transcripts. Set `DASHBOARD_PASSWORD` to require a password.

### Windows notes

The project is written to run on Windows, macOS and Linux (paths use `pathlib`, every file is read and written
as UTF-8, audio is converted with the bundled ffmpeg, and the bot needs no Unix-only features). It is developed and
tested on Linux; the Windows-specific risks were checked in the code and covered by tests where possible, but the full
app has **not** been run on a Windows computer yet. If you hit a Windows-only problem, please report it.

- Use PowerShell or Windows Terminal. Amharic text displays correctly there; the old `cmd.exe` window may not.
- The first model download may print a warning about symlinks. It is harmless (it only uses more disk space);
  turning on Windows "Developer Mode" removes it.
- A project path with spaces is fine.
- The speech benchmark (`python -m eval.run_asr_eval`) cannot report peak memory on Windows and shows it as empty.

### Troubleshooting

| Symptom | What to try |
|---|---|
| `python: command not found` or the wrong version | Install Python 3.11 to 3.13 from python.org. On Windows tick "Add Python to PATH" |
| PowerShell blocks `Activate.ps1` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer `Y`, try again |
| `ModuleNotFoundError` | The virtual environment is not active. Run the activate line again, then `pip install -r requirements.txt` |
| Bot starts but does not answer | Check the token in `.env`, that only one copy of the bot is running, and that you messaged the right bot |
| Telegram error `Conflict: terminated by other getUpdates` | Another copy of the bot is running somewhere. Stop it |
| Dashboard shows `TypeError: Failed to fetch dynamically imported module` or an icon name as text | The browser tab was opened before the dashboard (re)started, or the dashboard stopped (for example the PC slept) while the page was open. Stop it with Ctrl+C, run `python -m scripts.dashboard` again, then reload the page with Ctrl+F5. If it persists, try another browser or turn off extensions for 127.0.0.1 |
| Mini App says "couldn't connect" or "failed to load" | The tunnel stopped or its address changed. Restart the tunnel, update `MINIAPP_PUBLIC_URL`, restart the bot, send `/app` again |
| Voice message fails | Run `python scripts/check_env.py`; confirm `requirements-asr.txt` was installed and `HF_TOKEN` is set; the first run downloads the model |
| Out of memory while loading the model | It needs about 6.4 GB while loading and about 4 GB afterwards. Close other programs |

Never commit `.env` or paste tokens into chat, issues or code. If a token is exposed, revoke it (`/revoke` in
@BotFather; delete it on huggingface.co). More detail: [`docs/telegram_setup.md`](docs/telegram_setup.md).

## Developer notes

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

### Speech recognition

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

## Deployment status

| Part | Hosted on | Notes |
|---|---|---|
| Website (`site/`) | Vercel, from the GitHub `main` branch | Static, bilingual landing page. Hosts no bot logic, Mini App or data. Set **Root Directory** to `site`, framework preset "Other" |
| Operator dashboard (`app/`) | Streamlit Community Cloud, from GitHub | Main file `app/main.py`, dependencies in `app/requirements.txt`, secrets `DASHBOARD_PASSWORD` and `DASHBOARD_SEED_DEMO`. Separate demo database; sleeps when idle |
| Telegram bot and Mini App | One demo machine | The bot connects out to Telegram. The Mini App is exposed over HTTPS through a free Cloudflare quick tunnel, whose address changes on restart, so "Error 1033" or "failed to load" means the demo machine slept or the tunnel restarted |

The bot and the Mini App need an always-on process with the speech model and a persistent database, which a serverless
host such as Vercel cannot provide. A permanent setup needs an always-on host with a fixed HTTPS address (below).

### Hosting options

Any public host must provide: a process that keeps running (the bot waits for Telegram all day), about 6 to 8 GB of
RAM for the speech model, a **persistent disk** (the database is a file, so without one, listings vanish on restart),
a **fixed HTTPS address** for the Mini App, and secrets as environment variables.

| Option | Good | Bad |
|---|---|---|
| **Small VPS with 8 GB RAM** (Hetzner, DigitalOcean, Contabo, Oracle Cloud free tier) with Docker or systemd and Caddy for HTTPS. **Recommended** beyond a demo | Full control, stable address, persistent disk, cheapest for 8 GB | You manage the server; some providers need card verification |
| **Container platform** (Railway, Render, Fly.io) | Handles HTTPS and restarts | A persistent disk and 8 GB RAM cost more; most deploy from GitHub, so the repo would need mirroring there |
| **Hugging Face Spaces (Docker)** | Free CPU tier with plenty of RAM, stable `hf.space` address, good for a hackathon demo | Free Spaces sleep when idle and lose the disk on restart unless storage is paid for |
| **Your own computer** with a Cloudflare named tunnel | Free | Only works while the computer is on and online |
| **Vercel, Netlify, other serverless hosts** | | **Not suitable:** they run short functions, not an always-on bot with a model and a local database, and not the Streamlit dashboard, which needs a live connection |
| **Streamlit Community Cloud** (dashboard only) | Free, deploys from GitHub, uses the slim `app/requirements.txt` | Its database is separate from the bot's (demo data only), sleeps when idle. Steps: [docs/APP_OVERVIEW.md](docs/APP_OVERVIEW.md#hosting-the-dashboard-online-not-on-vercel) |

Prices and free-tier terms change, so check each provider's current terms. Host the speech model yourself: do not
send private user audio to a third-party speech service. Before going public also: turn on the submission allowlist,
back up the SQLite file on a schedule, and use fresh tokens. A Dockerfile and a deployment guide are not written yet.

## Repository layout

| Path | Purpose |
|---|---|
| `config.py`, `logging_config.py` | Settings from environment variables; logging with secret redaction |
| `db/` | SQLite schema and data access |
| `services/` | Business logic shared by all frontends |
| `audio/` | Convert audio to 16 kHz mono WAV and chunk it |
| `asr/` | Speech recognition and field extraction |
| `bot/` | Telegram bot (Aiogram): menu, selling, browsing, voice |
| `miniapp/` | Mini App server: JSON API, Telegram sign-in check, the screens (`static/`) |
| `app/` | Streamlit dashboard (overview, listings, prices, speech evaluation) and its slim `requirements.txt` |
| `eval/` | WER/CER evaluation |
| `leyu/` | Access to the public Leyu datasets on Hugging Face (for evaluation) |
| `tests/` | pytest tests |
| `docs/` | Project documents, [`APP_OVERVIEW.md`](docs/APP_OVERVIEW.md), screenshots |
| `scripts/` | `check_env.py`, `text_cli.py` (terminal demo), `dev_miniapp.py` (browser preview), `dashboard.py` (local dashboard) |
| `site/`, `vercel.json` | Static website for Vercel (QR code, how-to, screenshots, in Amharic and English) |

## Documentation

- [`docs/APP_OVERVIEW.md`](docs/APP_OVERVIEW.md): the whole app explained for judges and new readers (start point, how users
  proceed, flow, components, hosting).
- [`docs/asr_evaluation.md`](docs/asr_evaluation.md): speech model comparison and limits.
- [`docs/telegram_setup.md`](docs/telegram_setup.md): creating and configuring the bot.
- [`CONTRIBUTING.md`](CONTRIBUTING.md): setup, rules for changes, good first issues.

## Roadmap

Done: foundation, database, text MVP, speech recognition, Telegram bot, Mini App, Streamlit dashboard, public website,
hosted dashboard.
Next: evaluate speech recognition on short market sentences recorded by native speakers, have a fluent speaker review all
Amharic wording, write a Dockerfile and deploy the bot and Mini App to an always-on server. Ideas for newcomers are in
[`CONTRIBUTING.md`](CONTRIBUTING.md).

## Contributing

Contributions are welcome, especially from Amharic speakers. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for setup, the
rules every change must respect (confirmation first, nothing invented, secrets never committed) and a list of good first
issues. Never commit `.env`, tokens, audio recordings or model files.

## Data, models and licences

| Resource | Licence | Use here |
|---|---|---|
| This project's code | Apache-2.0 (`LICENSE`) | |
| Leyu Amharic datasets (huggingface.co/leyu-amharic) | CC BY 4.0, credit to Leyu | Evaluation only; nothing is trained on them and no audio is stored |
| BuzzASR/amharic | MIT (fine-tuned from OpenAI Whisper large-v3) | Default speech model; "open weights", training data not reviewed |
| chappM/whisper-amharic-small-v2 | OpenRAIL (use restrictions) | Evaluated and rejected (about 86% WER) |
| Aiogram | MIT | Telegram bot |
| aiohttp | Apache-2.0 and MIT | Mini App server |
| Streamlit | Apache-2.0 | Dashboard |
| PyTorch, Transformers, Datasets, Accelerate, Hugging Face Hub | BSD-style / Apache-2.0 | Run the speech model |
| NumPy, pandas, soundfile, python-dotenv, jiwer, pytest | BSD / Apache-2.0 / MIT | Data, audio, config, metrics, tests |
| imageio-ffmpeg (bundles FFmpeg) | BSD-2-Clause wrapper; FFmpeg has its own LGPL/GPL terms | Audio conversion |
| SQLite | Public domain | Database |

Datasets and model weights are downloaded at runtime and are never committed. Licences were read from package metadata
and model cards; check upstream terms before commercial use.

## AI tools disclosure

Built with Cursor (AI coding assistant). The project owner decided the product scope, the stack, the Mini App addition,
the pilot crops and markets, and the review and confirmation rules.

## Licence

Code: Apache License 2.0 (see [`LICENSE`](LICENSE)). Leyu data keeps its own licence and requires attribution to Leyu.
