# Bot and Mini App service

This folder is the install list for the one Render web service that runs both the Telegram bot
(`bot/`) and the Mini App (`miniapp/`). They stay in their own folders because `services/` and
`db/` are shared with the dashboard. Render's Root Directory must stay empty.

Build command: `pip install -r telegram/requirements.txt`
Start command: `python -m bot`

Full steps: [`docs/DEPLOY_RENDER.md`](../docs/DEPLOY_RENDER.md).
