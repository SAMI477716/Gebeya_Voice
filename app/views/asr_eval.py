"""ASR evaluation: results written by ``python -m eval.run_asr_eval``."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app import data
from app.style import hero


def _pct(x):
    return f"{x * 100:.1f}%"


def render(conn, settings) -> None:
    st.markdown(hero("የንግግር ማወቂያ ግምገማ · Speech recognition evaluation", "How well the speech model understands Amharic"),
                unsafe_allow_html=True)
    st.markdown(
        '<div class="gv-warn">These numbers use <b>long, formal read speech</b> from the public Leyu '
        "datasets, not short market sentences. Treat them as a model comparison, not as the accuracy "
        "sellers will see. Lower is better. A WER above 50% means output must always be checked by a "
        "person, which is why every listing needs confirmation.</div>",
        unsafe_allow_html=True,
    )
    files = data.load_eval_files()
    if not files:
        st.info("No evaluation results yet. Run `python -m eval.run_asr_eval` to create some.")
        return

    rows = []
    for f in files:
        s, d = f.data["summary"], f.data
        folded = s["overall"]["folded"]
        rows.append({
            "File": f.name,
            "Model": d.get("model_id"),
            "Precision": d["sample"].get("dtype") or "float32",
            "Clips": folded["n_clips"],
            "Chunk (s)": f'{d["sample"]["chunk_seconds"]:g}' if d["sample"].get("chunk_seconds") else "-",
            "WER": _pct(folded["wer"]),
            "CER": _pct(folded["cer"]),
            "Real-time factor": s["real_time_factor"],
            "Peak memory (MB)": s["peak_rss_mb"],
            "Run at": d.get("created_utc"),
        })
    best = min(files, key=lambda f: f.data["summary"]["overall"]["folded"]["wer"])
    b = best.data["summary"]["overall"]["folded"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Best word error rate (WER)", _pct(b["wer"]), help=f"Lowest WER among the results: {best.name}")
    m2.metric("Its character error rate (CER)", _pct(b["cer"]))
    m3.metric("Result files", len(files))
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("Real-time factor 0.2 means 10 s of audio took about 2 s. WER/CER compare words/characters "
               "against the reference after folding look-alike Amharic letters.")

    chosen = st.selectbox("Look at the individual clips of", [f.name for f in files])
    selected = next(f for f in files if f.name == chosen)
    clips = pd.DataFrame(selected.data["clips"])
    cols = [c for c in ("dialect", "gender", "audio_seconds", "wer", "cer", "reference", "hypothesis") if c in clips]
    st.dataframe(clips[cols], hide_index=True, width="stretch")
    st.caption("Source: " + selected.data.get("data_attribution", "Leyu datasets"))
