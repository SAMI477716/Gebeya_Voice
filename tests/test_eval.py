import pytest

from eval.metrics import corpus_error_rates, normalize_for_eval, utterance_error_rates
from eval.sampling import select_clips
from leyu.hf_public import ClipMeta, repo_id

# ----------------------------------------------------------------------- metrics


def test_normalisation_removes_punctuation_and_folds_homophones():
    assert normalize_for_eval("ሰላም፣ ሠላም።\nአዳማ!") == "ሰላም ሰላም አዳማ"
    assert normalize_for_eval("ሐዋሳ", fold=True) == "ሀዋሳ"
    assert normalize_for_eval("ሐዋሳ", fold=False) == "ሐዋሳ"
    assert normalize_for_eval("  Hello,   WORLD! ") == "hello world"


def test_identical_text_has_zero_error():
    assert utterance_error_rates("ጤፍ አምስት ኩንታል", "ጤፍ አምስት ኩንታል።") == (0.0, 0.0)


def test_one_substituted_word_in_four():
    wer, cer = utterance_error_rates("ab cd ef gh", "ab cd xx gh")
    assert wer == pytest.approx(0.25)
    assert cer == pytest.approx(2 / 11)  # two character substitutions, 11 reference characters


def test_cer_hand_computed():
    assert utterance_error_rates("ab cd", "ab ce")[1] == pytest.approx(0.2)


def test_homophone_spelling_difference_counts_only_when_not_folded():
    assert utterance_error_rates("ሀዋሳ በቆሎ", "ሐዋሳ በቆሎ", fold=True)[0] == 0.0
    assert utterance_error_rates("ሀዋሳ በቆሎ", "ሐዋሳ በቆሎ", fold=False)[0] == 0.5


def test_empty_hypothesis_is_a_full_error():
    assert utterance_error_rates("ጤፍ አምስት", "") == (1.0, 1.0)
    assert utterance_error_rates("ጤፍ አምስት", "   ።") == (1.0, 1.0)


def test_empty_reference_is_rejected():
    with pytest.raises(ValueError):
        utterance_error_rates("።", "ጤፍ")


def test_corpus_rates_are_pooled_not_averaged():
    # Utterance 1: 1 error / 1 word. Utterance 2: 0 errors / 9 words. Pooled WER = 1/10, not 0.5.
    refs = ["a", "b c d e f g h i j"]
    hyps = ["x", "b c d e f g h i j"]
    rates = corpus_error_rates(refs, hyps)
    assert rates.wer == pytest.approx(0.1) and rates.n_ref_words == 10 and rates.n_utterances == 2


def test_corpus_counts_empty_hypotheses_as_full_errors():
    rates = corpus_error_rates(["ab cd", "ef"], ["", "ef"])
    assert rates.wer == pytest.approx(2 / 3) and rates.cer == pytest.approx(5 / 7)


def test_corpus_skips_empty_references_and_checks_lengths():
    assert corpus_error_rates(["።", "ab"], ["x", "ab"]).n_utterances == 1
    with pytest.raises(ValueError):
        corpus_error_rates(["ab"], [])
    with pytest.raises(ValueError):
        corpus_error_rates(["።"], ["x"])


# ----------------------------------------------------------------------- sampling


def clip(i, text, speaker, gender, dialect="shewa"):
    return ClipMeta(dialect, "data/train-00000.parquet", i, text, speaker, gender)


def make_pool(n=60):
    return [clip(i, f"ይህ የሙከራ አረፍተ ነገር ቁጥር {i} ነው እባክዎ ያንብቡ እና ድምፁን በጥሩ ሁኔታ ይቅረጹ", f"s{i % 20}", "female" if i % 3 else "male")
            for i in range(n)]


def test_sampling_is_reproducible_and_seed_dependent():
    pool = make_pool()
    a = [c.row for c in select_clips(pool, 8, seed=1)]
    assert a == [c.row for c in select_clips(pool, 8, seed=1)]
    assert a != [c.row for c in select_clips(pool, 8, seed=2)]


def test_sampling_limits_per_speaker_and_balances_gender():
    chosen = select_clips(make_pool(), 8, max_per_speaker=1)
    assert len(chosen) == 8 and len({c.speaker_id for c in chosen}) == 8
    genders = [c.gender for c in chosen]
    assert genders.count("male") == genders.count("female") == 4


def test_sampling_removes_duplicate_transcripts_even_across_calls():
    text = "ይህ አንድ ተመሳሳይ አረፍተ ነገር ነው እባክዎ ያንብቡ ሁሉም ሰው በተመሳሳይ ሁኔታ"
    pool = [clip(i, text, f"s{i}", "female") for i in range(5)]
    seen: set[str] = set()
    assert len(select_clips(pool, 5, seen_texts=seen)) == 1
    assert select_clips(pool, 5, seen_texts=seen) == []


def test_sampling_filters_by_length_and_handles_small_pools():
    pool = [clip(0, "አጭር", "a", "male"), clip(1, "x" * 700, "b", "male"),
            clip(2, "ይህ ትክክለኛ ርዝመት ያለው አረፍተ ነገር ነው እባክዎ ያንብቡ እና ድምፁን በጥሩ ሁኔታ ይቅረጹ", "c", "female")]
    assert [c.row for c in select_clips(pool, 10)] == [2]


def test_clip_ref_has_no_speaker_id():
    c = clip(7, "x" * 50, "secret-speaker", "male")
    assert "secret-speaker" not in c.clip_ref and c.clip_ref.endswith("#7")


def test_repo_id_and_unknown_dialect():
    assert repo_id("shewa") == "leyu-amharic/leyu-amharic-shewa-dialect"
    with pytest.raises(ValueError):
        repo_id("klingon")


def test_peak_memory_is_none_where_the_resource_module_does_not_exist(monkeypatch):
    import sys

    from eval import run_asr_eval

    assert isinstance(run_asr_eval.peak_memory_mb(), float)
    monkeypatch.setitem(sys.modules, "resource", None)  # what Windows looks like to `import resource`
    assert run_asr_eval.peak_memory_mb() is None
