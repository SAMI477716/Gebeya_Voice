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
| **Bot and Mini App server** | <https://gebeya-voice.onrender.com/> | Always-on Render service. Text listings, search and prices. Voice needs a larger machine |
| **Operator dashboard** | <https://gebeyavoice-dashboard.streamlit.app/> | Streamlit app on Streamlit Community Cloud. Password protected; fully labelled demo data |
| **Source code** | <https://github.com/SAMI477716/Gebeya_Voice> | Apache-2.0 |

The bot and the Mini App run together on Render at <https://gebeya-voice.onrender.com/>. The website and the
dashboard are hosted separately. The Mini App is launched from the bot, not from the Vercel site. See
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
11. [Deployment status](#deployment-status) 
12. [Repository layout](#repository-layout) and [documentation](#documentation)
13. [Roadmap](#roadmap), [contributing](#contributing), [licences](#data-models-and-licences), [developers](#developers)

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

If the Mini App says "failed to load", send `/app` again and tap the new button. A voice note on the hosted bot gets
"could not transcribe": the speech model does not fit this plan. Typing a listing works. To run everything yourself,
including voice, see [Run it locally](#run-it-locally).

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

![Gebeya Voice architecture: three frontends and a static website on top, shared services with a confirmation gate, a speech and extraction pipeline, and one SQLite database](docs/architecture.png)

<sub>Vector source: [`docs/architecture.svg`](docs/architecture.svg). The colours show where each part is hosted.</sub>

<details>
<summary>Text version of the diagram</summary>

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

</details>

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
- **Demo listings and prices** (teff, maize, onion, coffee, wheat, berbere, garlic, lentils, ginger and beloke) and the crop and market spellings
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
- **Hosting.** The bot and Mini App are on Render (`https://gebeya-voice.onrender.com/`), one paid service with 512 MB
  of RAM. Text listings, search and prices work. Voice is transcribed by the speech service on the demo
  machine when `ASR_REMOTE_URL` is set; it stops when that machine is off. The model needs about 8 GB while loading.
  The hosted dashboard has its own demo database and is not connected to the bot's data. The Render database starts empty.


**Needs a fluent Amharic reviewer:** the number words, unit spellings and every Amharic message
were written by an AI assistant and have not been verified by a native speaker.

## Deployment status

| Part | Hosted on | Notes |
|---|---|---|
| Website (`site/`) | Vercel, from the GitHub `main` branch | Static, bilingual landing page. Hosts no bot logic, Mini App or data. Set **Root Directory** to `site`, framework preset "Other" |
| Operator dashboard (`app/`) | Streamlit Community Cloud, from GitHub | Main file `app/main.py`, dependencies in `app/requirements.txt`, secrets `DASHBOARD_PASSWORD` and `DASHBOARD_SEED_DEMO`. Separate demo database; sleeps when idle |
| Telegram bot and Mini App | Render, <https://gebeya-voice.onrender.com/> | One process (`python -m bot`) serves both, from the GitHub `main` branch. Fixed HTTPS address, 1 GB disk for `gebeya.db`. Voice is off on this plan. Setup notes: [`docs/DEPLOY_RENDER.md`](docs/DEPLOY_RENDER.md) |


> **The bot and Mini App no longer depend on the demo machine.** They stay up at
> <https://gebeya-voice.onrender.com/> while that service is running. Listings typed there are kept on its disk.
> A voice note is answered with "could not transcribe" until the speech model runs on a machine with about 8 GB of RAM.
> The website and the dashboard are still separate. Only one process may use the bot token.

## Repository layout

| Path | Purpose |
|---|---|
| `config.py`, `logging_config.py` | Settings from environment variables; logging with secret redaction |
| `db/` | SQLite schema and data access |
| `services/` | Business logic shared by all frontends |
| `audio/` | Convert audio to 16 kHz mono WAV and chunk it |
| `asr/` | Speech recognition and field extraction |
| `bot/` | Telegram bot (Aiogram): menu, selling, browsing, voice. Started together with the Mini App |
| `miniapp/` | Mini App server: JSON API, Telegram sign-in check, the screens (`static/`) |
| `telegram/` | Render install list for that one bot + Mini App service (`requirements.txt`) |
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
hosted dashboard, and the bot plus Mini App on Render (<https://gebeya-voice.onrender.com/>).
Next: evaluate speech recognition on short market sentences recorded by native speakers, have a fluent speaker review all
Amharic wording, and run the speech model beside the Render service so voice works on the hosted bot. Ideas for newcomers are in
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

## Developers

| Name | Email |
|---|---|
| Samuel Zewude | [samiye.123samiye@gmail.com](mailto:samiye.123samiye@gmail.com) |
| Kidus Shawel Girma | [kidusanshawel@gmail.com](mailto:kidusanshawel@gmail.com) |
| Fiyori Alemseged | [Fiyorialemseged77@gmail.com](mailto:Fiyorialemseged77@gmail.com) |
| Lidya Seyoum | [lidyaseyoum07@gmail.com](mailto:lidyaseyoum07@gmail.com) |
