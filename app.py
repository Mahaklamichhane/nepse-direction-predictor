"""NEPSE Direction Predictor. Start with:  streamlit run app.py"""
import streamlit as st

from src import ui

st.set_page_config(page_title="NEPSE Direction Predictor", page_icon="📈", layout="wide")
ui.html(ui.CSS)
page = st.navigation([
    st.Page("views/home.py", title="Home", default=True),
    st.Page("views/charts.py", title="Charts"),
    st.Page("views/accuracy.py", title="Model accuracy"),
    st.Page("views/upload.py", title="Upload data"),
], position="top")

st.title("NEPSE Direction Predictor", anchor=False)
ui.html('<div class="note"><b>Study project only. Not investment advice.</b></div>')

available = ui.names()
if not available:
    st.error("No price data found. Run `python scraper.py` first, or upload a CSV.")
    if page.title != "Upload data":
        st.stop()
else:
    if st.session_state.get("symbol") not in available:
        st.session_state["symbol"] = next(iter(available))
    st.selectbox("Search for a company or the index", list(available), key="symbol",
                 format_func=lambda s: f"{s} · {available[s]}")
page.run()
