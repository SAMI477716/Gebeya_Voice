# Running the Telegram bot and Mini App

The bot and the Mini App server run in one process (`python -m bot`), so they share one database
and one speech model. The bot uses long polling, so it needs no public address. The Mini App needs a
public HTTPS address because Telegram only opens HTTPS pages.

**Status:** covered by automated tests that replay Telegram updates and signed Mini App requests, and
tried manually by the project owner in real Telegram (text and voice listings, the Mini App screens). There
has been no wider user testing. Report anything that behaves differently.

## 1. Create the bot (once)

1. In Telegram, open `@BotFather`, send `/newbot` and follow the prompts.
2. Copy the token it gives you. Treat it like a password.
3. Put it in your local `.env` (this file is git-ignored; never share or commit it):

   ```
   TELEGRAM_BOT_TOKEN=<the token>
   HF_TOKEN=<a new Hugging Face read token; revoke the one that was pasted in chat>
   ```

4. Optional: to limit who can submit listings during the demo, add Telegram user IDs (you can get yours
   from `@userinfobot`) as `DEMO_ALLOWED_TELEGRAM_IDS=111111,222222`. Everyone can still search and
   see prices. This is access control only; it does not verify that someone is a real farmer.

## 2. Speech model

The default is `BuzzASR/amharic` in bfloat16 (about 4 GB of RAM, plus a short peak while loading), chosen
from the benchmark in `docs/asr_evaluation.md`. It downloads on the first voice message, which can take a
minute; later messages are faster. Typed messages work without any model. To check speed on your computer,
run `python -m eval.run_asr_eval --per-dialect 1 --dtype bfloat16` and then the same with
`--dtype float32`, and compare `real_time_factor` (lower is faster). If float32 is faster on your CPU, set
`ASR_DTYPE=float32` in `.env`. `ASR_MODEL_ID=chappM/whisper-amharic-small-v2` selects the small, less
accurate model.

## 3. Start it

```bash
source .venv/bin/activate
python -m db.seed --demo        # reference data and clearly labelled demo data (first time only)
python -m bot                   # bot + Mini App server on 127.0.0.1:8742
```

Open your bot in Telegram and send `/start`.

## 4. Make the Mini App reachable (HTTPS)

In a second terminal, start a free tunnel to port 8742. With Cloudflare's tool (no account needed):

```bash
cloudflared tunnel --url http://127.0.0.1:8742
```

It prints an address like `https://something.trycloudflare.com`. Put it in `.env` as
`MINIAPP_PUBLIC_URL=https://something.trycloudflare.com`, then restart `python -m bot`. The bot sets
its menu button and `/app` to open it. The tunnel address changes each time it is restarted. The page
has five screens: Sell (voice or text), Review and confirm, Find, Prices and My listings. Tap the
menu button next to the message box, or send `/app`.

### Look at the Mini App without Telegram

To check the screens in a normal browser (no bot token needed), run:

```bash
python -m scripts.dev_miniapp --fake-voice     # then open http://127.0.0.1:8750
```

It uses a throwaway database and a made-up signed-in user, so nothing real is touched.
`--fake-voice` replaces speech recognition with a fixed sentence so the voice flow can be tried
without loading the model. This preview is for looking at the screens only: the real Telegram
sign-in has to be tested with your bot.

## What to try

| Do this | Expect |
|---|---|
| Tap **Sell**, type `20 quintal maize in Adama 3800 birr` | A review with the details it understood. Nothing is saved yet |
| Press **Confirm** | "Saved", and the listing appears under **Find** |
| Tap **Sell**, send a voice message | "I heard: ..." followed by the same review |
| Leave the market out | No Confirm button, and a list of what is still needed |
| Use the **Change** buttons | Pick a crop, market or unit, or type a number |
| **Find**: `maize in Adama` | Matching confirmed listings; the price is labelled as the seller's asking price |
| **Prices**: `teff price in Adama` | A recorded price with source and date, labelled demo data or outdated |
| **My listings** | Your listings, with a Withdraw button |

## Privacy and logging

- Voice messages are processed in memory and never stored or sent to another service. Only the
  transcript is kept, in the draft.
- Normal logging does not record message text, transcripts or Telegram IDs. Do not run with
  `LOG_LEVEL=DEBUG` on a shared machine: the Telegram library then logs full updates.
- Secrets (the bot token, the Hugging Face token) are removed from log output, including error traces.

## Mini App API

Every call except `/api/health` needs the header `Authorization: tma <Telegram initData>`, which the
server verifies with the bot token. Endpoints: `/api/me`, `/api/reference`, `POST /api/drafts`,
`POST /api/drafts/voice` (raw audio body), `POST /api/transcribe`, `GET|PATCH /api/drafts/{id}`,
`POST /api/drafts/{id}/confirm|cancel`, `GET /api/listings`, `GET /api/listings/mine`,
`POST /api/listings/{id}/withdraw`, `GET /api/prices`. At most 6 voice requests per minute per user.
