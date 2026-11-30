# Deploy the bot and Mini App on Render

The live service is <https://gebeya-voice.onrender.com/>. The steps below are how that service was created.

One paid web service runs both. `python -m bot` starts Telegram long polling and the Mini App
HTTP server in the same process, on the same SQLite file. Two Render services would be two
databases and two pollers on one bot token, so they are not split.

The $7 plan (0.5 CPU, 512 MB RAM) runs text listings, search and prices. It cannot load the
speech model (about 4 GB, peaking near 8 GB).
Voice on this plan uses the speech service on the demo machine (`python -m scripts.asr_server`).
Set `ASR_REMOTE_URL` to that service's HTTPS address and `ASR_REMOTE_TOKEN` to the same secret
on both sides. The recording is sent there, transcribed, and not stored. Voice stops working
when the demo machine or its tunnel is down; typing a listing still works. A plan with 8 GB
of RAM or more can load the model itself (`pip install -r requirements-asr.txt`) and leave
these two variables unset.

## Before you click Deploy

Stop every other process that uses this bot token (the demo machine). Telegram allows one
poller. Two copies both drop offline with "terminated by other getUpdates".

## Form values (New Web Service, Python 3)

Leave **Root Directory** empty. Render must see `bot/`, `miniapp/`, `services/` and `db/`.
The folder `telegram/` only holds the install list, because the dashboard also imports those packages.

| Field | Value |
|---|---|
| Branch | `main` |
| Root Directory | empty |
| Build Command | `pip install -r telegram/requirements.txt` |
| Start Command | `python -m bot` |
| Instance | $7 / month, 0.5 CPU, 512 MB RAM |
| Health Check Path | `/api/health` |

Under Advanced, add:

| Key | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | the token from BotFather (mark it secret) |
| `DATABASE_PATH` | `/var/data/gebeya.db` |

Add a persistent disk named `gebeya-data`, mount path `/var/data`, size 1 GB. The disk is a
small extra charge. Without it, listings disappear on every redeploy.

Do not set `MINIAPP_HOST`, `MINIAPP_PORT` or `MINIAPP_PUBLIC_URL`. On Render the app reads
`PORT` and `RENDER_EXTERNAL_URL` itself and binds `0.0.0.0`.

Leave the instance count at 1.

## After deploy

The log line `Bot @GebeyaVoiceBot is running` means it is up. Open the bot and tap the Mini
App button. The first database is empty: nothing is copied from the demo machine.
