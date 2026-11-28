import pytest

from asr.transcribe import ASRError
from db import seed, store
from services import drafts, voice
from services.voice import VoiceError
from tests.helpers import FakeTranscriber, wav_bytes



@pytest.fixture
def conn(tmp_path):
    connection = store.connect(tmp_path / "voice.db")
    store.init_db(connection)
    seed.seed_reference(connection)
    yield connection
    connection.close()


@pytest.fixture
def farmer(conn):
    return drafts.get_submitter(conn, 8001, "Voice Farmer")


def test_voice_note_becomes_a_reviewable_draft_not_a_listing(conn, farmer):
    fake = FakeTranscriber("20 quintal maize in Adama 3800 birr per quintal")
    review, result = voice.create_draft_from_voice(conn, farmer, wav_bytes(2.0), fake)
    assert result.text.startswith("20 quintal")
    assert review.input_type == "voice" and review.status == "pending_review"
    assert review.transcript == result.text
    assert store.search_listings(conn) == []  # nothing is published before confirmation


def test_audio_is_not_stored_with_the_draft(conn, farmer):
    review, _ = voice.create_draft_from_voice(conn, farmer, wav_bytes(1.5), FakeTranscriber("maize Adama"))
    assert store.get_draft(conn, review.draft_id).audio_path is None


def test_long_audio_is_sent_as_ordered_chunks(conn, farmer):
    fake = FakeTranscriber("maize")
    voice.transcribe_audio(wav_bytes(65.0), fake)
    chunks = fake.calls[0]
    assert len(chunks) >= 3
    assert [c.index for c in chunks] == list(range(len(chunks)))


@pytest.mark.parametrize("audio, fragment", [
    (wav_bytes(0.2), "too short"),
    (wav_bytes(2.0, amplitude=0.0), "could not hear"),
    (b"this is not audio at all", "could not be read"),
])
def test_unusable_audio_gives_a_clear_error_without_calling_the_model(audio, fragment):
    fake = FakeTranscriber("x")
    with pytest.raises(VoiceError) as caught:
        voice.transcribe_audio(audio, fake)
    assert fragment in caught.value.message.en
    assert caught.value.message.am
    assert fake.calls == []


def test_oversized_upload_is_rejected_before_decoding(monkeypatch):
    monkeypatch.setattr(voice, "MAX_UPLOAD_BYTES", 10)
    with pytest.raises(VoiceError) as caught:
        voice.transcribe_audio(b"x" * 11, FakeTranscriber("x"))
    assert "too large" in caught.value.message.en


def test_empty_transcript_is_reported_as_no_speech(conn, farmer):
    with pytest.raises(VoiceError) as caught:
        voice.create_draft_from_voice(conn, farmer, wav_bytes(2.0), FakeTranscriber("   "))
    assert caught.value.message == voice.NO_SPEECH
    with conn:
        assert conn.execute("SELECT COUNT(*) FROM drafts").fetchone()[0] == 0


def test_model_failure_falls_back_to_typing(conn, farmer):
    fake = FakeTranscriber(error=ASRError("model could not be loaded"))
    with pytest.raises(VoiceError) as caught:
        voice.create_draft_from_voice(conn, farmer, wav_bytes(2.0), fake)
    assert caught.value.message == voice.ASR_UNAVAILABLE
    assert "type" in caught.value.message.en
