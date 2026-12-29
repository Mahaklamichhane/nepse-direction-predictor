"""Look and feel, plus the data helpers every page shares."""
from html import escape

import pandas as pd
import streamlit as st

from .data import DATA_DIR, clean, load_companies
from .model import predict_next, walk_forward

UP, DOWN, BLUE, AMBER, VIOLET = "#1fae74", "#e5575c", "#3987e5", "#c98500", "#9085e9"
CARD, LINE, TEXT, MUTED = "#121821", "#222c38", "#e6edf3", "#93a1b1"

CSS = f"""<style>
.block-container {{max-width:1120px; padding-top:4.5rem; padding-bottom:3rem}}
#MainMenu, footer {{visibility:hidden}}
.note {{border-left:3px solid {AMBER}; background:{CARD}; padding:.55rem .9rem; border-radius:6px;
  font-size:.9rem; margin-bottom:.4rem}}
.grid {{display:grid; grid-template-columns:repeat(auto-fit,minmax(200px,1fr)); gap:14px; margin:.4rem 0 1rem}}
.card {{background:{CARD}; border:1px solid {LINE}; border-radius:12px; padding:1.1rem 1.2rem}}
.card .k {{color:{MUTED}; font-size:.85rem}}
.card .v {{font-size:1.75rem; font-weight:600; line-height:1.3; font-variant-numeric:tabular-nums}}
.card .s {{color:{MUTED}; font-size:.88rem}}
.hero .v {{font-size:2.5rem}}
.up {{color:{UP}!important}} .down {{color:#f0777b!important}}
.bar {{height:8px; border-radius:4px; background:{DOWN}; overflow:hidden; margin:.7rem 0 .4rem}}
.bar i {{display:block; height:100%; background:{UP}; border-right:2px solid {CARD}}}
.cm {{width:100%; border-collapse:separate; border-spacing:4px; font-size:.88rem}}
.cm td {{border-radius:6px; padding:.6rem; text-align:center; font-variant-numeric:tabular-nums}}
.cm th {{color:{MUTED}; font-weight:500; text-align:center; padding:.2rem}}
.cm .ok {{background:rgba(57,135,229,.28)}} .cm .no {{background:#1a222d}}
@media(max-width:640px) {{.hero .v {{font-size:2rem}} .block-container {{padding-left:1rem; padding-right:1rem}}}}
</style>"""


def html(text: str) -> None:
    st.markdown(text, unsafe_allow_html=True)


def card(label: str, value: str, small: str = "", tone: str = "", extra: str = "") -> str:
    return (f'<div class="card {extra}"><div class="k">{label}</div>'
            f'<div class="v {tone}">{value}</div><div class="s">{small}</div></div>')


@st.cache_data(show_spinner=False)
def _read(symbol: str, modified: float) -> pd.DataFrame:
    return clean(pd.read_csv(DATA_DIR / f"{symbol}.csv"))[0]


def saved_prices(symbol: str) -> pd.DataFrame | None:
    path = DATA_DIR / f"{symbol}.csv"
    return _read(symbol, path.stat().st_mtime) if path.exists() else None


def uploads() -> dict:
    return st.session_state.setdefault("uploads", {})


def prices(symbol: str) -> pd.DataFrame:
    return uploads().get(symbol, saved_prices(symbol))


def names() -> dict[str, str]:
    known = {"NEPSE": "NEPSE Index", **load_companies().set_index("symbol")["name"].to_dict()}
    found = {s: n for s, n in known.items() if (DATA_DIR / f"{s}.csv").exists()}
    return found | {s: known.get(s, "Uploaded data") for s in uploads()}


@st.cache_data(show_spinner="Testing the models on past data...", max_entries=40)
def evaluate(frame: pd.DataFrame):
    return walk_forward(frame)


@st.cache_data(show_spinner="Training on the latest data...", max_entries=40)
def predict(frame: pd.DataFrame) -> dict:
    return predict_next(frame)


def heading(title: str) -> None:
    symbol = st.session_state["symbol"]
    st.subheader(f"{title}: {escape(names()[symbol])}", anchor=False)
    if symbol in uploads():
        st.caption("Using the data you uploaded in this visit.")
