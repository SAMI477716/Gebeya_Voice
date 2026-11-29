# Deploy the bot and Mini App on Render

This replaces the tunnel and the demo machine with one always-on service. Render gives the service a fixed
`https://gebeya-voice.onrender.com`-style address, and the app reads it automatically (`RENDER_EXTERNAL_URL`),
so the Mini App button always points at the right place.

## Steps

1. Stop any other copy of the bot (the demo machine). Only one process may poll a bot token.
2. In Render: **New, Blueprint**, pick the `SAMI477716/Gebeya_Voice` repository. It reads `render.yaml`.
3. Enter `TELEGRAM_BOT_TOKEN` when asked (never commit it).
4. Apply. The first build takes a few minutes. When the log says `Bot @GebeyaVoiceBot is running`, open the bot and tap the Mini App button.

## Plans and what they allow

| Plan | RAM | Works |
|---|---|---|
| Free | 512 MB | Not suitable: sleeps after 15 minutes (the bot stops) and loses its database on restart. |
| Starter (default in `render.yaml`) | 512 MB | Bot, Mini App, listings, prices, search, typed entry. Voice shows its honest "could not transcribe" message. The 1 GB disk keeps `gebeya.db`. |
| Pro or larger (4 GB+) | 4 GB+ | Everything including voice. Set the build argument `INSTALL_ASR=1` and `ASR_DTYPE=bfloat16`. The model downloads on first voice use (set `HF_TOKEN` to avoid rate limits). |

Always-on web services and disks are paid on Render; check the current prices on their pricing page.

## Notes

- One instance only. The bot uses long polling and SQLite, so do not scale to several instances.
- The Streamlit dashboard stays on Streamlit Community Cloud with its own demo data. It is not part of this service.
- The database starts empty on Render. Existing demo data on the old machine is not copied.
