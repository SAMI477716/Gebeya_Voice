"""The hosted bot forwards a recording to the project's own speech service."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from services.remote_asr import transcribe_remote
from services.voice import VoiceError
from tests.helpers import wav_bytes


class _Server(ThreadingHTTPServer):
    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Handler)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length)
        token = self.headers.get("Authorization")
        if token != "Bearer test-token":
            self._send(401, {"en": "no", "am": "አይ"})
            return
        if body == b"bad":
            self._send(422, {"en": "The recording is too short.", "am": "ቅጂው በጣም አጭር ነው።"})
            return
        self._send(200, {
            "text": "teff in Adama",
            "chunk_texts": ["teff in Adama"],
            "model_id": "BuzzASR/amharic",
            "model_revision": "abc",
            "audio_seconds": 1.5,
            "runtime_s": 0.4,
            "device": "cpu",
        })

    def _send(self, status, payload):
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


@pytest.fixture
def speech_url():
    server = _Server()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()


def test_remote_transcription_returns_the_text(speech_url):
    result = transcribe_remote(wav_bytes(1.0), speech_url, "test-token")
    assert result.text == "teff in Adama"
    assert result.model_id == "BuzzASR/amharic"
    assert result.audio_seconds == 1.5


def test_remote_service_error_is_shown_to_the_user(speech_url):
    with pytest.raises(VoiceError) as caught:
        transcribe_remote(b"bad", speech_url, "test-token")
    assert caught.value.message.en == "The recording is too short."


def test_unreachable_speech_service_asks_the_user_to_type():
    with pytest.raises(VoiceError) as caught:
        transcribe_remote(b"audio", "http://127.0.0.1:1", "test-token")
    assert "type your listing" in caught.value.message.en
