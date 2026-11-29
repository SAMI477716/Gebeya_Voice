# Gebeya Voice: app overview

This page explains the whole app in one place for judges and new readers. It describes what the code in this
repository does today. For setup commands see the [README](../README.md); for speech accuracy see
[`asr_evaluation.md`](asr_evaluation.md).

## In one paragraph

Gebeya Voice (ገበያ ድምፅ) is a voice-first, Amharic-first assistant for agricultural product listings in Ethiopia. A
seller speaks or types what they want to sell, the app proposes the details (crop, quantity, unit, market, price),
the seller reviews and explicitly confirms, and only then is a listing saved. Buyers search confirmed listings and
see recorded market prices with their source and date. It is a pilot with demo data.

## Where to start: the Telegram bot

**The start point is the Telegram bot [@GebeyaVoiceBot](https://t.me/GebeyaVoiceBot). It is not the Vercel link.**

Everything a user does begins in a chat with the bot (send `/start`). The bot and the Mini App are served by the
project's own Python program, not by Vercel.

## How a user proceeds

There are two ways to use the app. Both use the same rules and the same database.

1. **Entirely inside the bot chat.** `/start` shows four menu buttons under the message box:

   | Button | What it does |
   |---|---|
   | ምርት ለመሸጥ · Sell | Send a voice message or type what you want to sell, review, confirm |
   | ምርት ፈልግ · Find | Look for a crop in a market (by text or voice) |
   | ዋጋ · Prices | See the latest recorded price for a crop and market |
   | የእኔ ዝርዝሮች · My listings | See your listings and withdraw one |

2. **In the Mini App.** The Mini App is a small web app that opens full screen inside Telegram, with photos of the
   crops and bigger buttons. Open it by:
   - tapping the **Mini App** button the bot sends after `/start`,
   - sending `/app` and tapping the button, or
   - tapping the menu button next to the message box, labelled **Launch the Gebeya Mini-app**.

   The Mini App has five screens: Sell, Review and confirm, Find, Prices, My listings.

The keyboard of four buttons is set as persistent, so Telegram keeps it available; whether it appears expanded or
collapsed is Telegram's choice. When the user taps the close (X) button, the Mini App asks Telegram to show its own
"Changes that you made may not be saved. Cancel / Close anyway" box, so a half-finished review is not lost by accident.
Telegram draws that box, so its wording depends on the app version and language. A Mini App cannot detect that it was
closed.

## What the Vercel site is, and why it exists

<https://gebeya-voice.vercel.app/> is a **static, bilingual (Amharic and English) launcher and landing page**. It
contains:

- a button and a QR code that open the bot in Telegram,
- a short how-to for the bot and the Mini App,
- screenshots and a list of the crops in the pilot,
- a link to the source code.

It exists to give judges and other people **one stable public link** to find the bot, because the Mini App address
(a temporary tunnel) changes. Vercel only serves the files in [`site/`](../site/) (see [`vercel.json`](../vercel.json)).
It hosts **no bot logic, no Mini App and no data**. If the site were removed, the bot, the Mini App and the dashboard
would keep working exactly the same.

## End-to-end flow

```
voice message or typed text
        |
        v
 audio -> 16 kHz mono (ffmpeg)         (voice only; audio is processed in memory and not stored)
        |
        v
 speech recognition (BuzzASR/amharic)  (voice only; CPU, one recording at a time)
        |
        v
 rule-based field extraction           crop, quantity, unit, market, price, date
        |                              (missing stays missing; unclear is flagged with choices)
        v
 DRAFT  (status: pending_review)
        |
        v
 REVIEW  the seller sees what was heard and every field, and can correct any of them
        |
        v
 explicit CONFIRM  (a button in the bot, a tick box and button in the Mini App)
        |
        v
 services/drafts.confirm_draft  ->  published LISTING
        |
        v
 Find (listings)  /  Prices (recorded observations)  /  My listings (view, withdraw)
```

`services/drafts.confirm_draft` is the only code path that creates a listing, and the bot, the Mini App and the
dashboard all go through it. Nothing is saved or published without that explicit confirmation.

## Components and where each runs

```
                  Telegram app (phone or desktop)
                 /                               \
     chat with @GebeyaVoiceBot              Mini App (full screen web page)
                 |                               |  HTTPS
                 |                      Cloudflare quick tunnel (temporary)
                 |                               |
        +--------+-------------------------------+---------+
        |  One machine, one Python process: python -m bot  |
        |    Aiogram bot (polls Telegram, no public port)  |
        |    aiohttp Mini App server + JSON API (:8742)    |
        |    speech model loaded once, shared              |
        |           services/  (shared business rules)     |
        |           SQLite file: data/gebeya.db            |
        +--------------------------------------------------+
                 |
   Streamlit operator dashboard (separate process, :8743, this computer only)

   Vercel: static launcher site (site/)   -- separate, links to the bot, no data
```

| Component | What it is | Where it runs |
|---|---|---|
| Telegram bot (`bot/`) | Aiogram 3. Menus, buttons, voice messages. Connects out to Telegram, so it needs no public address | The project machine |
| Mini App server (`miniapp/`) | aiohttp. Serves the static page in `miniapp/static/` and a JSON API. Every API call is checked against Telegram's signed `initData` | Same process as the bot, port 8742 |
| Shared services (`services/`) | Drafts, listings, prices, voice, rate limiting. Same rules for every frontend | Inside the same process |
| Speech and extraction (`audio/`, `asr/`) | ffmpeg conversion, the speech model, rule-based extraction | Inside the same process |
| Database (`db/`) | SQLite, one file | The project machine, `data/gebeya.db` |
| Operator dashboard (`app/`) | Streamlit: overview, listings, prices, speech evaluation. Optional password | The project machine, localhost only, port 8743 (see [The operator dashboard](#the-operator-dashboard-streamlit)) |
| Launcher site (`site/`) | Static HTML and CSS | Vercel, deployed from the GitHub `main` branch |
| Tunnel | A free Cloudflare quick tunnel that gives the Mini App an HTTPS address | The project machine, temporary |

### Why the Mini App can show "Error 1033" or "failed to load"

Telegram only opens Mini Apps over HTTPS. The demo gets an HTTPS address from a free Cloudflare quick tunnel. Those
addresses are random, last only while the tunnel process runs, and the demo machine can go to sleep. When the
tunnel stops or restarts, the old address no longer works and Cloudflare shows **Error 1033** (or the Mini App says
"failed to load" or "couldn't connect"). The bot chat itself keeps working while the bot process runs because it does
not use the tunnel. To recover, send `/app` to the bot and tap the **new** button (old buttons keep the old address).
A permanent fix needs an always-on host with a fixed HTTPS address (see "Deploying publicly" in the README).

## The operator dashboard (Streamlit)

The dashboard is the **operator's window** into the pilot. It is for the people running or judging the project, not for
sellers or buyers, who only ever use the bot and the Mini App. It is optional: the bot and the Mini App work the same
whether or not it is running. It is not the start point and it is not the Vercel site.

**What it is for**
- Show evidence instead of claims: how many drafts were started, how many became confirmed listings, which prices are
  recorded and how old they are, and how accurate the speech model really is.
- Let an operator look at the data and record price observations without opening the database file.
- Keep the project honest: demo rows are labelled, old prices are labelled outdated, and the speech page states what the
  accuracy numbers do and do not measure.

**Pages**

| Page | What it shows |
|---|---|
| Overview (አጠቃላይ) | Counts of published and withdrawn listings, confirmed price observations and the draft-to-confirmation funnel |
| Listings (ዝርዝሮች) | Confirmed listings with the seller's asking price, kept apart from market prices; demo rows labelled |
| Market prices (ዋጋዎች) | Recorded price observations with source, date, market and unit. An operator can record a new one, then confirm or reject it; buyers see nothing until it is confirmed |
| Speech evaluation (ግምገማ) | Word and character error rates from `eval/run_asr_eval`, with the caveat about the test data |

**Useful controls:** a search box and filters on the Listings page, CSV download for listings and prices, a
**Refresh data** button, a **Sign out** button when a password is set, and a confirmation rate on the Overview
(confirmed drafts divided by drafts the seller decided, so abandoned drafts do not count against it).

**Who is signed in:** the sidebar shows the signed-in name. Sign-in is by password only, so the name is a label you
choose with `DASHBOARD_USERNAME` in `.env` (or in the Streamlit Secrets); it is not a login credential and the default is
"Dashboard operator". Changes made on the dashboard are still recorded under the single built-in operator account.

**What it does not show:** Telegram IDs and voice transcripts.

**How it works.** It is a separate Streamlit process (`app/`) that reads the same SQLite database as the bot and uses
the same `services/` code, so the numbers match what users see. It listens on `127.0.0.1:8743`, which means only the
machine it runs on can open it. Setting `DASHBOARD_PASSWORD` in `.env` adds a password screen. If you ever put it on a
public address (for example a temporary tunnel for a demo), always set a password first; with no password it is open
to anyone who has the link.

```bash
python -m scripts.dashboard      # then open http://127.0.0.1:8743
```

For a quick demo on another device, run a second tunnel to port 8743 the same way as for the Mini App
(`cloudflared tunnel --url http://127.0.0.1:8743`). The address is temporary and changes each time.

### Hosting the dashboard online (not on Vercel)

Vercel cannot run the dashboard. Streamlit is a long-running Python server that keeps a live connection open to the
browser, and Vercel only runs short, stateless functions. Use a host that can run a Python process, for example
**Streamlit Community Cloud** (free, deploys from GitHub):

1. Sign in at <https://share.streamlit.io> with the GitHub account that owns the repository and allow access to it.
2. Choose **Create app**, then **Deploy a public app from GitHub**. Repository `SAMI477716/Gebeya_Voice`, branch `main`,
   main file path `app/main.py`.
3. Open **Advanced settings**, pick Python 3.12 and paste these into **Secrets**:

   ```toml
   DASHBOARD_PASSWORD = "choose-a-strong-password"
   DASHBOARD_SEED_DEMO = "1"
   ```

4. Press **Deploy**. The host installs `app/requirements.txt` (only Streamlit, pandas and python-dotenv, not the speech
   model) and gives you an address ending in `.streamlit.app`.

What to expect: the hosted dashboard has **its own database**, filled with the labelled DEMO data on first start
(`DASHBOARD_SEED_DEMO`). It does **not** show the live bot's data, because the bot's SQLite file lives on the machine
that runs the bot. Anything recorded in the hosted dashboard is lost when the host restarts it. Free apps go to sleep
after a period without visitors and wake up when opened. To see real data, run the dashboard on the same machine as the
bot (`python -m scripts.dashboard`). Always set a password before the address is public.

## Data model highlights

The schema is in [`db/schema.sql`](../db/schema.sql).

- **Asking price and market price are separate.** A seller's `asking_price` lives on the `listings` table. Observed
  market prices live in `price_observations`, each with a source, source type, observation date, unit and status.
  They are never mixed or averaged together.
- **Nothing is invented.** Price and date are nullable. If a seller does not state a price, it stays `NULL` and the
  app says "not recorded". Quantity, crop, market and unit are required before a draft can be confirmed.
- **Drafts versus listings.** A `draft` is a proposal (transcript plus extracted fields, status `pending_review`). A
  `listing` exists only after confirmation, and can later be withdrawn.
- **Price observations are reviewed.** A new price starts as `pending_review` and is shown to buyers only when
  `confirmed`. Old observations are labelled outdated; none is described as live.
- **Demo data is flagged.** Rows carry an `is_demo` flag and are labelled DEMO in every frontend.
- **Privacy.** Audio is not stored. Buyer-facing listing views do not include Telegram IDs.

## Safety and principles

- Speech recognition and extraction are only proposals; a person confirms.
- Missing values are never invented; unclear ones are flagged with choices.
- Asking prices and observed prices are kept apart. Prices show source and date and are never called live.
- Mini App requests are authenticated with Telegram's signed `initData`, which expires after 24 hours.
- Optional allowlist (`DEMO_ALLOWED_TELEGRAM_IDS`) limits who can submit listings in the demo. It is access control,
  not proof that someone is a real farmer or merchant.
- Voice requests are rate limited per user, and uploads have a size limit.
- Secrets live in `.env`, which is never committed; repository tests check that no tokens or data files are tracked.

## Limits

- **Speech accuracy is limited.** The default model scored about **53% word error rate** (24% character error rate)
  on unseen, long, formal read speech from public datasets. Short market sentences have not been measured. This is
  why every listing needs human confirmation.
- **Demo data.** Listings and prices are illustrative, labelled DEMO, and are not official or live.
- **Crop photos in the Mini App are AI-generated illustrations**, not photos of real stock.
- **Amharic wording is unreviewed.** All Amharic text, number words and unit spellings were written by an AI
  assistant and have not been checked by a native speaker.
- **No production hosting.** The demo runs from a single machine and can be offline; the tunnel address is temporary.
- **No user study** with sellers or buyers yet. Out of scope for this pilot: notifications, alerts, other languages,
  buyer-seller chat, payments.

## How to run it

Short version (full steps, including Windows, are in the [README](../README.md#quick-start-run-the-app)):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -r requirements-asr.txt --extra-index-url https://download.pytorch.org/whl/cpu
cp .env.example .env                 # add TELEGRAM_BOT_TOKEN and HF_TOKEN
python -m db.seed --demo             # database with labelled demo data
python -m bot                        # the bot and the Mini App server
python -m scripts.dashboard          # optional operator dashboard on http://127.0.0.1:8743
python -m scripts.dev_miniapp --fake-voice   # Mini App in a browser, no Telegram needed
python -m pytest                     # tests
```

To open the Mini App inside Telegram, run `cloudflared tunnel --url http://127.0.0.1:8742`, put the printed
address in `.env` as `MINIAPP_PUBLIC_URL`, and restart the bot. Never commit `.env` or paste tokens anywhere; revoke
any token that was exposed.
