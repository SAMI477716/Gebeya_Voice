import subprocess

import numpy as np
import pytest
import soundfile as sf

from audio import preprocess as pp
from audio.preprocess import AudioError

SR = 16_000


def speech_like(seconds: float, sr: int = SR, pauses_at: tuple[float, ...] = (), pause_len: float = 0.4,
                seed: int = 0) -> np.ndarray:
    """Noisy tone bursts with silent gaps, a stand-in for speech with pauses."""
    rng = np.random.default_rng(seed)
    t = np.arange(int(seconds * sr)) / sr
    signal = 0.3 * np.sin(2 * np.pi * 220 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3 * t))
    signal += 0.05 * rng.standard_normal(len(t))
    for p in pauses_at:
        signal[int(p * sr): int((p + pause_len) * sr)] = 0.0
    return signal.astype(np.float32)


def encode(tmp_path, name, samples, sr, channels=1, codec_args=()):
    """Write a WAV then re-encode it with ffmpeg into the requested format."""
    wav = tmp_path / "src.wav"
    data = np.stack([samples] * channels, axis=1) if channels > 1 else samples
    sf.write(str(wav), data, sr)
    out = tmp_path / name
    subprocess.run([pp._ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(wav), *codec_args, str(out)],
                   check=True)
    return out


# ----------------------------------------------------------------------- formats


@pytest.mark.parametrize("name,codec", [
    ("note.ogg", ("-c:a", "libopus")),
    ("note.oga", ("-c:a", "libopus")),
    ("note.mp3", ("-c:a", "libmp3lame")),
    ("note.m4a", ("-c:a", "aac")),
    ("note.webm", ("-c:a", "libopus")),
    ("note.flac", ("-c:a", "flac")),
    ("note.wav", ()),
])
def test_common_formats_decode_to_mono_16k(tmp_path, name, codec):
    src = encode(tmp_path, name, speech_like(3.0, 44_100), 44_100, channels=2, codec_args=codec)
    samples = pp.decode_audio(pp.validate_audio_file(src))
    assert samples.dtype == np.float32 and samples.ndim == 1
    assert abs(len(samples) / SR - 3.0) < 0.15
    assert np.max(np.abs(samples)) <= 1.0 and np.sqrt(np.mean(samples ** 2)) > 0.05


def test_convert_to_wav_gives_valid_mono_16k_pcm(tmp_path):
    src = encode(tmp_path, "voice.ogg", speech_like(2.0, 48_000), 48_000, channels=2,
                 codec_args=("-c:a", "libopus"))
    out = pp.convert_to_wav(src, tmp_path / "out" / "converted.wav")
    info = sf.info(str(out))
    assert (info.samplerate, info.channels, info.subtype, info.format) == (16_000, 1, "PCM_16", "WAV")
    assert abs(info.duration - 2.0) < 0.15


def test_decode_from_bytes(tmp_path):
    src = encode(tmp_path, "b.flac", speech_like(1.5), SR, codec_args=("-c:a", "flac"))
    assert abs(len(pp.decode_audio(src.read_bytes())) / SR - 1.5) < 0.1


def test_non_16k_sources_are_resampled(tmp_path):
    for sr in (8_000, 22_050, 48_000):
        src = encode(tmp_path, f"r{sr}.wav", speech_like(2.0, sr), sr)
        assert abs(len(pp.decode_audio(src)) / SR - 2.0) < 0.05


# ----------------------------------------------------------------------- validation


def test_validation_rejects_bad_files(tmp_path, monkeypatch):
    with pytest.raises(AudioError):
        pp.validate_audio_file(tmp_path / "missing.ogg")
    (tmp_path / "x.exe").write_bytes(b"data")
    with pytest.raises(AudioError):
        pp.validate_audio_file(tmp_path / "x.exe")
    (tmp_path / "empty.wav").write_bytes(b"")
    with pytest.raises(AudioError):
        pp.validate_audio_file(tmp_path / "empty.wav")
    (tmp_path / "big.wav").write_bytes(b"x" * 100)
    monkeypatch.setattr(pp, "MAX_UPLOAD_BYTES", 50)
    with pytest.raises(AudioError):
        pp.validate_audio_file(tmp_path / "big.wav")
    with pytest.raises(AudioError):
        pp.validate_audio_file(tmp_path)


def test_corrupt_audio_with_valid_extension_is_rejected(tmp_path):
    bad = tmp_path / "fake.ogg"
    bad.write_bytes(b"this is definitely not audio" * 50)
    with pytest.raises(AudioError):
        pp.prepare_audio(bad)


def test_ffmpeg_cannot_be_tricked_into_reading_other_files(tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("secret")
    trick = tmp_path / "trick.wav"
    trick.write_text(f"ffconcat version 1.0\nfile '{secret}'\n")
    with pytest.raises(AudioError):
        pp.prepare_audio(trick)


def test_silent_short_and_too_long_recordings_are_rejected(tmp_path):
    with pytest.raises(AudioError, match="silent"):
        pp.prepare_samples(np.zeros(SR * 2, dtype=np.float32))
    with pytest.raises(AudioError, match="short"):
        pp.prepare_samples(speech_like(0.2))
    with pytest.raises(AudioError, match="too long"):
        pp.prepare_samples(speech_like(20.0), max_duration_s=10)
    long_file = encode(tmp_path, "long.wav", speech_like(15.0), SR)
    with pytest.raises(AudioError, match="too long"):
        pp.prepare_audio(long_file, max_duration_s=5)


# ----------------------------------------------------------------------- chunking


def assert_valid_chunks(samples, chunks, max_s=30.0):
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert np.array_equal(np.concatenate([c.samples for c in chunks]), samples)
    assert all(len(c.samples) / SR <= max_s + 1e-6 for c in chunks)
    for earlier, later in zip(chunks, chunks[1:]):
        assert earlier.end_s == pytest.approx(later.start_s)


def test_short_audio_is_one_chunk():
    samples = speech_like(12.0)
    chunks = pp.split_into_chunks(samples)
    assert len(chunks) == 1 and np.array_equal(chunks[0].samples, samples)


def test_exactly_30_seconds_is_one_chunk():
    assert len(pp.split_into_chunks(speech_like(30.0))) == 1


def test_long_audio_is_split_in_order_without_losing_samples():
    samples = speech_like(95.0)
    chunks = pp.split_into_chunks(samples)
    assert len(chunks) == 4
    assert_valid_chunks(samples, chunks)
    for chunk in chunks[:-1]:
        assert 27.9 <= len(chunk.samples) / SR <= 30.0


def test_cuts_land_in_pauses_when_one_exists_in_the_search_window():
    # Pauses at 28.6 s and 57.4 s; cuts must fall inside them, not mid-"word".
    samples = speech_like(80.0, pauses_at=(28.6, 57.4), pause_len=0.4)
    chunks = pp.split_into_chunks(samples)
    cuts = [c.end_s for c in chunks[:-1]]
    assert 28.6 <= cuts[0] <= 29.0
    assert 57.4 <= cuts[1] <= 57.8
    assert_valid_chunks(samples, chunks)


def test_tiny_final_fragment_is_rebalanced():
    samples = speech_like(60.4)
    chunks = pp.split_into_chunks(samples)
    assert_valid_chunks(samples, chunks)
    assert all(len(c.samples) / SR >= 1.0 for c in chunks)
    assert len(chunks) == 3


def test_prepare_audio_end_to_end(tmp_path):
    src = encode(tmp_path, "long.ogg", speech_like(70.0, pauses_at=(28.8, 58.0)), SR,
                 codec_args=("-c:a", "libopus"))
    prepared = pp.prepare_audio(src)
    assert prepared.sample_rate == 16_000 and abs(prepared.duration_s - 70.0) < 0.2
    assert len(prepared.chunks) == 3
    assert all(len(c.samples) / SR <= 30.0 for c in prepared.chunks)
