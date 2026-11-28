import json
import time
from urllib.parse import parse_qsl, urlencode

import pytest

from miniapp.auth import InitDataError, sign_init_data, verify_init_data

TOKEN = "123456:TEST-TOKEN-not-real"


def fields(user_id=555, auth_date=None, **extra):
    return {
        "auth_date": str(int(time.time()) if auth_date is None else auth_date),
        "query_id": "AAH-test",
        "user": json.dumps({"id": user_id, "first_name": "Abebe", "last_name": "K", "username": "abebe"}),
        **extra,
    }


def test_valid_init_data_returns_the_signed_user():
    user = verify_init_data(sign_init_data(fields(), TOKEN), TOKEN)
    assert (user.id, user.first_name, user.username) == (555, "Abebe", "abebe")
    assert user.display_name == "Abebe K"


def test_wrong_bot_token_is_rejected():
    with pytest.raises(InitDataError):
        verify_init_data(sign_init_data(fields(), TOKEN), "999:other-token")


def test_tampered_user_id_is_rejected():
    pairs = dict(parse_qsl(sign_init_data(fields(user_id=555), TOKEN)))
    pairs["user"] = json.dumps({"id": 1, "first_name": "Admin"})
    with pytest.raises(InitDataError):
        verify_init_data(urlencode(pairs), TOKEN)


def test_missing_or_wrong_hash_is_rejected():
    plain = urlencode(fields())
    with pytest.raises(InitDataError):
        verify_init_data(plain, TOKEN)
    with pytest.raises(InitDataError):
        verify_init_data(plain + "&hash=" + "0" * 64, TOKEN)


def test_extra_signed_fields_are_part_of_the_signature():
    data = sign_init_data(fields(start_param="x"), TOKEN)
    assert verify_init_data(data, TOKEN).id == 555
    with pytest.raises(InitDataError):
        verify_init_data(data.replace("start_param=x", "start_param=y"), TOKEN)


def test_old_and_future_auth_dates_are_rejected():
    now = 2_000_000_000
    old = sign_init_data(fields(auth_date=now - 25 * 3600), TOKEN)
    future = sign_init_data(fields(auth_date=now + 3600), TOKEN)
    with pytest.raises(InitDataError):
        verify_init_data(old, TOKEN, now=now)
    with pytest.raises(InitDataError):
        verify_init_data(future, TOKEN, now=now)
    assert verify_init_data(sign_init_data(fields(auth_date=now - 3600), TOKEN), TOKEN, now=now).id == 555


def test_duplicate_fields_are_rejected():
    data = sign_init_data(fields(), TOKEN)
    with pytest.raises(InitDataError):
        verify_init_data(data + "&auth_date=1", TOKEN)


@pytest.mark.parametrize("bad", ["", "x" * 5000, "not a query string", "a=1&b"])
def test_garbage_is_rejected(bad):
    with pytest.raises(InitDataError):
        verify_init_data(bad, TOKEN)


@pytest.mark.parametrize("user", ['{"first_name": "NoId"}', '{"id": "5"}', '{"id": true}', '{"id": -3}', "[]", "nope"])
def test_signed_but_invalid_user_is_rejected(user):
    with pytest.raises(InitDataError):
        verify_init_data(sign_init_data(fields(user_id=1) | {"user": user}, TOKEN), TOKEN)


def test_missing_token_is_rejected():
    with pytest.raises(InitDataError):
        verify_init_data(sign_init_data(fields(), TOKEN), "")
