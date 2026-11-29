# Contributing to Gebeya Voice

Thank you for helping. The most valuable contributions are from **fluent Amharic speakers** and people who know
Ethiopian agricultural markets.

## Rules every change must respect

1. **A person confirms.** Speech recognition and extraction only propose. A listing is created only by
   `services/drafts.confirm_draft`, after an explicit confirmation. Do not add another path.
2. **Never invent a value.** Missing price, date or place stays missing (`NULL`), never a default.
3. **Asking prices and market prices stay separate.** Sellers' asking prices live in `listings`; observed market prices
   live in `price_observations`. Never show one as the other.
4. **Prices show source and date.** Old observations are labelled outdated and never called live. Demo data is labelled DEMO.
5. **Privacy.** Do not upload private audio or personal data to third-party services. Do not commit recordings, datasets,
   model weights, `.env` files, tokens or API keys. Logs must not contain tokens, transcripts or Telegram IDs.
6. **Pilot scope.** Notifications, alerts, extra languages, buyer-seller chat and payments are out of scope for now.

## Set up and test

Follow the [Quick start](README.md#quick-start-run-the-app). Then:

```bash
python -m pytest              # all tests must pass; no tokens or network are needed
```

Add a test for every change. Tests that protect a rule above should be shown to fail when the protection is removed.

## Where things are

See "Project layout" in the README. Business rules live in `services/` and are shared by the bot, the Mini App and the
dashboard, so change rules there, not in a frontend.

## Good first issues

- **Review the Amharic.** Check the wording in `services/display.py`, `bot/texts.py`, `asr/lexicon.py` (number words and
  units) and `miniapp/static/js/`. Open an issue or pull request with corrections. No coding needed.
- **Record market sentences.** Short phrases such as "ሃያ ኩንታል በቆሎ አዳማ ገበያ" with consent, plus the exact reference text, to
  evaluate speech recognition on real market speech (`python -m eval.review_sheet` helps a reviewer check outputs).
  Do not attach recordings to public issues; ask how to share them privately.
- **More crop and market spellings** (`db/reference_data.py`), including regional names, with a test in `tests/test_extract_fields.py`.
- **Dockerfile and a deployment guide** for an always-on server (see "Deploying publicly" in the README).
- **Windows and macOS testing.** Run the Quick start steps and report what breaks.
- **Accessibility pass on the Mini App** (screen reader labels, contrast, larger text).

## Pull requests

Keep them small and focused, explain what changed and why, and say how you tested it. By contributing you agree your work is
licensed under Apache-2.0 like the rest of the project.
