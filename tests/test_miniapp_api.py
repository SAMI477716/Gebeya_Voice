import time

import pytest
from aiohttp.test_utils import TestClient, TestServer

from asr.transcribe import ASRError
from config import Settings
from db import seed, store
from miniapp.server import create_app
from services.runtime import Runtime
from tests.helpers import BOT_TOKEN, FakeTranscriber, tma_header, wav_bytes


def make_settings(tmp_path, allowed=frozenset()):
    return Settings(telegram_bot_token=BOT_TOKEN, database_path=tmp_path / "api.db",
                    demo_allowed_telegram_ids=allowed)


@pytest.fixture
def fake():
    return FakeTranscriber("20 quintal maize in Adama 3800 birr per quintal")


@pytest.fixture
async def make_client(tmp_path, fake):
    created = []

    async def factory(allowed=frozenset(), demo=False) -> TestClient:
        settings = make_settings(tmp_path, allowed)
        with store.open_db(settings.database_path) as conn:
            seed.seed_reference(conn)
            if demo:
                seed.seed_demo(conn)
        client = TestClient(TestServer(create_app(Runtime(settings, lambda: fake))))
        await client.start_server()
        created.append(client)
        return client

    yield factory
    for client in created:
        await client.close()


@pytest.fixture
async def client(make_client):
    return await make_client(demo=True)


# --------------------------------------------------------------------------- auth


async def test_health_is_public_and_everything_else_needs_a_signature(client):
    assert (await client.get("/api/health")).status == 200
    for method, path in [("get", "/api/me"), ("get", "/api/reference"), ("get", "/api/listings"),
                         ("get", "/api/prices?crop=maize"), ("post", "/api/drafts"),
                         ("get", "/api/drafts/1"), ("get", "/api/listings/mine")]:
        response = await getattr(client, method)(path)
        assert response.status == 401, path
        assert (await response.json())["error"]["code"] == "unauthorized"


@pytest.mark.parametrize("headers", [
    {"Authorization": "Bearer abc"},
    {"Authorization": "tma garbage"},
    tma_header(token="999:other-token"),
    tma_header(auth_date=int(time.time()) - 3 * 24 * 3600),
])
async def test_forged_or_stale_credentials_are_rejected(client, headers):
    assert (await client.get("/api/me", headers=headers)).status == 401


async def test_me_reports_name_and_demo_access(make_client):
    open_client = await make_client()
    body = await (await open_client.get("/api/me", headers=tma_header(7, "Sara"))).json()
    assert body == {"display_name": "Sara", "language_code": None, "can_submit": True}
    limited = await make_client(allowed=frozenset({1}))
    assert (await (await limited.get("/api/me", headers=tma_header(7))).json())["can_submit"] is False


async def test_responses_carry_security_headers(client):
    response = await client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Cache-Control"] == "no-store"
    page = await client.get("/")
    assert page.status == 200 and "script-src 'self' https://telegram.org" in page.headers["Content-Security-Policy"]


async def test_static_files_cannot_escape_their_folder(client):
    for path in ("/static/../api.py", "/static/%2e%2e/api.py", "/static/..%2fapi.py"):
        assert (await client.get(path)).status in (403, 404)


# --------------------------------------------------------------------------- reference and search


async def test_reference_lists_crops_markets_and_units(client):
    body = await (await client.get("/api/reference", headers=tma_header())).json()
    assert {"teff", "maize", "onion", "coffee"} <= {c["key"] for c in body["crops"]}
    assert "adama" in {m["key"] for m in body["markets"]}
    assert [u["key"] for u in body["units"]] == ["quintal", "kg", "sack"]


async def test_search_by_filter_and_by_question(client):
    by_filter = await (await client.get("/api/listings?crop=teff&market=adama", headers=tma_header())).json()
    assert by_filter["status"] == "ok" and by_filter["includes_demo"] is True
    assert all(item["crop"]["key"] == "teff" for item in by_filter["listings"])
    assert "seller_id" not in by_filter["listings"][0] and "telegram_id" not in str(by_filter)
    by_question = await (await client.get("/api/listings", params={"q": "teff in Adama"}, headers=tma_header())).json()
    assert by_question["status"] == "ok"
    unknown = await (await client.get("/api/listings?crop=banana", headers=tma_header())).json()
    assert unknown["status"] == "not_understood" and unknown["listings"] == []


async def test_price_endpoint_labels_stale_unavailable_and_demo_data(client):
    fresh = await (await client.get("/api/prices?crop=teff&market=adama", headers=tma_header())).json()
    assert fresh["status"] == "fresh" and fresh["observation"]["is_demo"] is True
    assert fresh["observation"]["source_name"]
    stale = await (await client.get("/api/prices?crop=onion&market=meki", headers=tma_header())).json()
    assert stale["status"] == "stale" and "OUTDATED" in stale["message"]["en"]
    none = await (await client.get("/api/prices?crop=coffee", headers=tma_header())).json()
    assert none["status"] == "unavailable" and none["observation"] is None
    need = await (await client.get("/api/prices", headers=tma_header())).json()
    assert need["status"] == "need_crop"


# --------------------------------------------------------------------------- selling journey


async def test_text_draft_correct_confirm_then_listing_is_searchable(client):
    headers = tma_header(101, "Seller")
    created = await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=headers)
    assert created.status == 201
    review = (await created.json())["review"]
    assert review["can_confirm"] is True and review["status"] == "pending_review"
    before = (await (await client.get("/api/listings?crop=maize&market=adama", headers=tma_header())).json())["listings"]
    assert before == []  # a draft is not a listing

    fixed = await client.patch(f"/api/drafts/{review['draft_id']}", json={"corrections": {"asking_price": "3800"}}, headers=headers)
    price = next(f for f in (await fixed.json())["review"]["fields"] if f["name"] == "asking_price")
    assert price["value"] == 3800 and price["status"] == "user_provided"

    confirmed = await client.post(f"/api/drafts/{review['draft_id']}/confirm", json={}, headers=headers)
    assert confirmed.status == 201
    listing = (await confirmed.json())["listing"]
    assert listing["asking_price"] == 3800 and listing["status"] == "published"

    found = await (await client.get("/api/listings?crop=maize&market=adama", headers=tma_header())).json()
    assert listing["id"] in [item["id"] for item in found["listings"]]
    again = await client.post(f"/api/drafts/{review['draft_id']}/confirm", json={}, headers=headers)
    assert again.status in (400, 409)


async def test_confirm_is_refused_while_required_fields_are_missing(client):
    headers = tma_header(102)
    review = (await (await client.post("/api/drafts", json={"text": "I have some maize"}, headers=headers)).json())["review"]
    assert review["can_confirm"] is False and "quantity" in review["missing_required"]
    response = await client.post(f"/api/drafts/{review['draft_id']}/confirm", json={}, headers=headers)
    assert response.status == 422
    body = await response.json()
    assert "quantity" in body["error"]["problems"]


async def test_invalid_correction_changes_nothing(client):
    headers = tma_header(103)
    review = (await (await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=headers)).json())["review"]
    response = await client.patch(f"/api/drafts/{review['draft_id']}", json={"corrections": {"quantity": "-5", "market": "Atlantis"}}, headers=headers)
    assert response.status == 422
    assert set((await response.json())["error"]["problems"]) == {"quantity", "market"}
    after = (await (await client.get(f"/api/drafts/{review['draft_id']}", headers=headers)).json())["review"]
    assert next(f for f in after["fields"] if f["name"] == "quantity")["value"] == 20


async def test_users_cannot_see_change_or_confirm_each_others_drafts(client):
    owner, intruder = tma_header(201), tma_header(202)
    review = (await (await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=owner)).json())["review"]
    base = f"/api/drafts/{review['draft_id']}"
    assert (await client.get(base, headers=intruder)).status == 403
    assert (await client.patch(base, json={"corrections": {"asking_price": 1}}, headers=intruder)).status == 403
    assert (await client.post(base + "/confirm", json={}, headers=intruder)).status == 403
    assert (await client.post(base + "/cancel", json={}, headers=intruder)).status == 403
    assert (await client.get(base, headers=owner)).status == 200


async def test_cancelled_draft_never_becomes_a_listing(client):
    headers = tma_header(104)
    review = (await (await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=headers)).json())["review"]
    cancelled = await client.post(f"/api/drafts/{review['draft_id']}/cancel", json={}, headers=headers)
    assert (await cancelled.json())["review"]["status"] == "cancelled"
    assert (await client.post(f"/api/drafts/{review['draft_id']}/confirm", json={}, headers=headers)).status in (400, 409)
    assert (await (await client.get("/api/listings/mine", headers=headers)).json())["listings"] == []


async def test_withdraw_only_by_the_seller(client):
    seller, other = tma_header(301), tma_header(302)
    review = (await (await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=seller)).json())["review"]
    listing = (await (await client.post(f"/api/drafts/{review['draft_id']}/confirm", json={}, headers=seller)).json())["listing"]
    path = f"/api/listings/{listing['id']}/withdraw"
    assert (await client.post(path, headers=other)).status == 404
    assert (await (await client.get("/api/listings/mine", headers=seller)).json())["listings"][0]["status"] == "published"
    assert (await client.post(path, headers=seller)).status == 200
    found = await (await client.get("/api/listings?crop=maize&market=adama", headers=other)).json()
    assert listing["id"] not in [i["id"] for i in found["listings"]]


async def test_demo_allowlist_blocks_unlisted_submitters_but_not_buyers(make_client):
    client = await make_client(allowed=frozenset({1}), demo=True)
    blocked = await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=tma_header(2))
    assert blocked.status == 403
    assert (await client.get("/api/listings?crop=teff", headers=tma_header(2))).status == 200
    assert (await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=tma_header(1))).status == 201


# --------------------------------------------------------------------------- voice


async def test_voice_note_becomes_a_voice_draft(client, fake):
    response = await client.post("/api/drafts/voice", data=wav_bytes(2.0), headers=tma_header(401))
    assert response.status == 201
    review = (await response.json())["review"]
    assert review["input_type"] == "voice" and review["transcript"] == fake.text
    assert review["can_confirm"] is True
    assert len(fake.calls) == 1


async def test_transcribe_endpoint_returns_text_only(client, fake):
    body = await (await client.post("/api/transcribe", data=wav_bytes(1.5), headers=tma_header(402))).json()
    assert body == {"text": fake.text}


@pytest.mark.parametrize("payload, status", [(b"", 422), (b"not audio at all", 422), (wav_bytes(0.1), 422)])
async def test_bad_audio_is_a_clear_422(client, fake, payload, status):
    response = await client.post("/api/drafts/voice", data=payload, headers=tma_header(403))
    assert response.status == status
    error = (await response.json())["error"]
    assert error["message"]["en"] and error["message"]["am"]
    assert fake.calls == []


async def test_oversized_upload_is_refused(client, monkeypatch):
    import miniapp.api as api
    monkeypatch.setattr(api, "MAX_UPLOAD_BYTES", 100)
    response = await client.post("/api/drafts/voice", data=b"x" * 101, headers=tma_header(404))
    assert response.status == 422


async def test_model_failure_is_reported_without_internals(make_client, tmp_path):
    broken = FakeTranscriber(error=ASRError("secret path /home/ubuntu/model"))
    settings = make_settings(tmp_path)
    with store.open_db(settings.database_path) as conn:
        seed.seed_reference(conn)
    client = TestClient(TestServer(create_app(Runtime(settings, lambda: broken))))
    await client.start_server()
    try:
        response = await client.post("/api/drafts/voice", data=wav_bytes(2.0), headers=tma_header(405))
        text = await response.text()
        assert response.status == 422 and "type" in text and "/home/ubuntu" not in text
    finally:
        await client.close()


async def test_voice_is_rate_limited_per_user(client):
    statuses = [(await client.post("/api/transcribe", data=wav_bytes(1.5), headers=tma_header(406))).status for _ in range(8)]
    assert statuses[:6] == [200] * 6 and statuses[6:] == [429, 429]
    assert (await client.post("/api/transcribe", data=wav_bytes(1.5), headers=tma_header(407))).status == 200


# --------------------------------------------------------------------------- input validation


@pytest.mark.parametrize("body", [b"", b"not json", b"[1,2]", b'{"text": 5}', b'{"text": ""}', b'{"text": "' + b"x" * 3000 + b'"}'])
async def test_bad_json_bodies_are_422_not_500(client, body):
    response = await client.post("/api/drafts", data=body, headers={**tma_header(501), "Content-Type": "application/json"})
    assert response.status == 422


@pytest.mark.parametrize("corrections", [None, [], "x", {"quantity": [1]}, {"quantity": True}, {"quantity": {"a": 1}}])
async def test_bad_correction_payloads_are_422(client, corrections):
    headers = tma_header(502)
    review = (await (await client.post("/api/drafts", json={"text": "20 quintal maize in Adama"}, headers=headers)).json())["review"]
    response = await client.patch(f"/api/drafts/{review['draft_id']}", json={"corrections": corrections}, headers=headers)
    assert response.status == 422


async def test_unknown_ids_and_junk_paths_are_404(client):
    headers = tma_header(503)
    assert (await client.get("/api/drafts/999999", headers=headers)).status == 404
    assert (await client.get("/api/drafts/abc", headers=headers)).status == 404
    assert (await client.post("/api/listings/abc/withdraw", headers=headers)).status == 404
    assert (await client.get("/api/nope", headers=headers)).status == 404


async def test_sql_injection_text_is_just_text(client):
    headers = tma_header(504)
    response = await client.post("/api/drafts", json={"text": "maize'; DROP TABLE listings;-- 5 quintal Adama"}, headers=headers)
    assert response.status == 201
    assert (await client.get("/api/listings?crop=maize%27%3B--", headers=headers)).status == 200
    assert (await client.get("/api/listings/mine", headers=headers)).status == 200


async def test_health_never_exposes_sign_in_data_unless_the_preview_script_asks(client, tmp_path):
    assert await (await client.get("/api/health")).json() == {"ok": True}
    settings = make_settings(tmp_path / "preview")
    with store.open_db(settings.database_path) as conn:
        seed.seed_reference(conn)
    preview = TestClient(TestServer(create_app(Runtime(settings), dev_init_data="signed-for-preview")))
    await preview.start_server()
    try:
        assert (await (await preview.get("/api/health")).json())["dev_init_data"] == "signed-for-preview"
        assert (await preview.get("/api/me")).status == 401  # the data itself must still verify
    finally:
        await preview.close()


async def test_all_static_assets_load_with_script_mime_types(client):
    page = await (await client.get("/")).text()
    assert "/static/js/main.js" in page and "innerHTML" not in page
    for path in ("/static/js/main.js", "/static/js/api.js", "/static/js/screens/review.js", "/static/css/app.css"):
        response = await client.get(path)
        assert response.status == 200, path
    assert "javascript" in (await client.get("/static/js/main.js")).headers["Content-Type"]


async def test_script_types_do_not_depend_on_the_operating_system(make_client, monkeypatch):
    from mimetypes import MimeTypes

    from aiohttp import web_fileresponse

    # Some Windows machines map these to text/plain in the registry, and aiohttp reads that.
    broken = MimeTypes()
    for extension in (".js", ".css", ".html"):
        broken.add_type("text/plain", extension)
    monkeypatch.setattr(web_fileresponse, "CONTENT_TYPES", broken)
    client = await make_client()
    assert (await client.get("/static/js/main.js")).headers["Content-Type"].startswith("text/javascript")
    assert (await client.get("/static/js/screens/home.js")).headers["Content-Type"].startswith("text/javascript")
    assert (await client.get("/static/css/app.css")).headers["Content-Type"].startswith("text/css")
    assert (await client.get("/")).headers["Content-Type"].startswith("text/html")


async def test_every_crop_has_a_photo_that_is_served_as_an_image(client):
    from db.reference_data import CROPS

    for crop in CROPS:
        response = await client.get(f"/static/img/crops/{crop.key}.jpg")
        assert response.status == 200, crop.key
        assert response.headers["Content-Type"].startswith("image/jpeg")
        body = await response.read()
        assert body[:3] == b"\xff\xd8\xff" and 5_000 < len(body) < 200_000


def test_the_photo_helper_knows_exactly_the_crops_in_the_database():
    import re
    from pathlib import Path

    from db.reference_data import CROPS

    script = (Path(__file__).resolve().parents[1] / "miniapp" / "static" / "js" / "ui.js").read_text(encoding="utf-8")
    keys = set(re.search(r"new Set\(\[(.*?)\]\)", script).group(1).replace('"', "").replace(" ", "").split(","))
    assert keys == {crop.key for crop in CROPS}
