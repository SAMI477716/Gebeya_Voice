"""Shared look: Ethiopic-capable fonts, branded header, cards and small helpers."""

import html

CSS = """
<style>
.stApp, .stMarkdown, .stDataFrame, button, input, textarea, select, label, p, h1, h2, h3, h4,
[data-testid="stMetric"], [data-testid="stSidebar"] {
  font-family: "Segoe UI", system-ui, -apple-system, "Noto Sans", "Noto Sans Ethiopic", "Nirmala UI", "Abyssinica SIL", "Nyala", sans-serif;
}
/* Streamlit draws its small icons (sidebar arrow, password eye, ...) with an icon font; never override it. */
[data-testid="stIconMaterial"], [data-testid="stIconMaterial"] * {
  font-family: "Material Symbols Rounded", "Material Symbols Outlined", "Material Icons" !important;
}
#MainMenu, footer { visibility: hidden; }
.block-container { padding: 4.6rem 2.5rem 3rem; max-width: 1200px; }
/* Streamlit pins a toolbar (Share, GitHub, ...) to the top; the top padding keeps the header card clear of it. */
[data-testid="stHeader"] { background: rgba(251, 248, 241, .92); }

.gv-hero {
  background: linear-gradient(135deg, #1b4332 0%, #2d6a4f 60%, #40916c 100%);
  color: #fff; border-radius: 18px; padding: 22px 26px; margin: 0 0 18px;
  box-shadow: 0 6px 18px rgba(27, 67, 50, .18);
}
.gv-hero h1 { color: #fff; font-size: 1.7rem; margin: 0; padding: 0; line-height: 1.25; }
.gv-hero p { color: #d8f3dc; margin: 6px 0 0; font-size: .95rem; }
.gv-hero .gv-pill {
  display: inline-block; background: #ffd166; color: #5c3b00; border-radius: 999px;
  padding: 2px 10px; font-size: .72rem; font-weight: 700; margin-left: 10px; vertical-align: middle;
}

[data-testid="stMetric"] {
  flex: 1 1 auto; min-height: 7.6rem; box-sizing: border-box;
  background: #fff; border: 1px solid #e6e0d2; border-left: 5px solid #2d6a4f;
  border-radius: 14px; padding: 14px 16px; box-shadow: 0 1px 3px rgba(0,0,0,.05);
}
[data-testid="stMetricLabel"] { color: #52606d; }
[data-testid="stMetricLabel"] p { white-space: normal; line-height: 1.35; overflow-wrap: normal; word-break: normal; }
[data-testid="stMetricLabel"] { min-height: 2.7em; }
[data-testid="stMetricValue"] { color: #1b4332; font-weight: 700; }

/* A row of cards is a grid with a fixed number of equal columns, so every card in it has the same width and height. */
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]) {
  display: grid; gap: 16px; grid-template-columns: repeat(4, minmax(0, 1fr)); align-items: stretch;
}
[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(3):last-child [data-testid="stMetric"]) {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
[data-testid="stColumn"]:has([data-testid="stMetric"]) {
  width: auto !important; min-width: 0 !important; display: flex; flex-direction: column;
}
[data-testid="stColumn"]:has([data-testid="stMetric"]) > [data-testid="stVerticalBlock"] { flex: 1 1 auto; }
[data-testid="stElementContainer"]:has(> [data-testid="stMetric"]) { flex: 1 1 auto; display: flex; width: 100%; }

h2, h3 { color: #1b4332; }
[data-testid="stDataFrame"] { border: 1px solid #e6e0d2; border-radius: 12px; overflow: hidden; }
[data-testid="stVerticalBlockBorderWrapper"] { border-radius: 14px; background: #fff; }
.stButton > button, .stDownloadButton > button { border-radius: 10px; font-weight: 600; }

[data-testid="stSidebar"] { border-right: 1px solid #e6e0d2; }
[data-testid="stSidebar"] [role="radiogroup"] label {
  padding: 8px 10px; border-radius: 10px; margin-bottom: 2px; width: 100%;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: #e4efe7; }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) { background: #d3e8da; font-weight: 700; }
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child { display: none; }

.gv-user { display:flex; align-items:center; gap:10px; background:#fff; border:1px solid #e6e0d2; border-radius:12px; padding:8px 12px; margin:2px 0 10px; }
.gv-user .gv-avatar { width:34px; height:34px; flex:0 0 34px; border-radius:50%; background:#1b4332; color:#fff; font-weight:700; display:flex; align-items:center; justify-content:center; }
.gv-user small { display:block; color:#52606d; font-size:.72rem; line-height:1.1; }
.gv-user b { color:#1b4332; line-height:1.25; overflow-wrap:anywhere; }
.gv-note { background:#e0f0ff; border-radius:10px; padding:10px 14px; margin:6px 0 14px; color:#12466e; }
.gv-warn { background:#fff3d6; border-radius:10px; padding:10px 14px; margin:6px 0 14px; color:#7a4b00; }
.gv-login { text-align: center; margin: 7vh auto 8px; max-width: 420px; }
.gv-login .gv-hero { text-align: center; }
.gv-badge { display:inline-block; border-radius:999px; padding:1px 9px; font-size:.78rem; font-weight:700; }
.gv-badge.ok { background:#d8f3dc; color:#1b4332; }
.gv-badge.old { background:#fde2d3; color:#8a3b12; }
/* Narrower windows (the sidebar takes about 300px): fewer cards per row, never squeezed words. */
@media (max-width: 1180px) {
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(3):last-child [data-testid="stMetric"]) {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@media (max-width: 899px) {
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] [data-testid="stMetric"]) {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 640px) {
  .block-container { padding-left: 1rem; padding-right: 1rem; }
  [data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"]:nth-child(4):last-child [data-testid="stMetric"]) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  [data-testid="stMetric"] { min-height: 6.8rem; }
  .gv-hero { padding: 16px 18px; } .gv-hero h1 { font-size: 1.3rem; }
}
</style>
"""

CHANNEL_NAMES = {"telegram": "Telegram bot", "miniapp": "Mini App", "streamlit": "Dashboard"}
INPUT_NAMES = {"voice": "Voice", "text": "Text"}


def hero(title: str, subtitle: str = "", pill: str = "") -> str:
    pill_html = f'<span class="gv-pill">{html.escape(pill)}</span>' if pill else ""
    sub = f"<p>{html.escape(subtitle)}</p>" if subtitle else ""
    return f'<div class="gv-hero"><h1>{html.escape(title)}{pill_html}</h1>{sub}</div>'


def pretty(counts: dict[str, int], names: dict[str, str]) -> dict[str, int]:
    """Friendly labels for chart axes; unknown keys are shown as they are."""
    return {names.get(key, key.replace("_", " ").title()): value for key, value in counts.items()}


def user_chip(name: str) -> str:
    name = (name or "").strip() or "Dashboard operator"
    return ('<div class="gv-user"><div class="gv-avatar">' + html.escape(name[:1].upper()) + '</div><div>'
            '<small>Signed in as · የገቡት</small><b>' + html.escape(name) + '</b></div></div>')
