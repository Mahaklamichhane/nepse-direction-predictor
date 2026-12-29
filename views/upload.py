import re

import streamlit as st

from src import ui
from src.data import COLUMNS, DataProblem, load_companies, quality_report
from src.upload import merge, read_upload

st.subheader("Upload new data", anchor=False)
st.markdown(f"Your CSV needs these columns: `{', '.join(COLUMNS)}`. Dates must look like `2026-12-28`. "
            "For the NEPSE index, put turnover in the volume column.")
st.download_button("Download an empty template", ",".join(COLUMNS) + "\n", "template.csv", "text/csv")

NEW = "A new company"
options = ["NEPSE", *load_companies()["symbol"], NEW]
choice = st.selectbox("Which company is this file for?", options)
symbol = st.text_input("New company symbol", max_chars=12).strip().upper() if choice == NEW else choice
file = st.file_uploader("CSV file", type="csv")

if st.button("Check file and retrain", type="primary", disabled=file is None):
    if not re.fullmatch(r"[A-Z0-9]{2,12}", symbol):
        st.error("Type the company symbol using 2 to 12 letters or numbers, for example HRL.")
        st.stop()
    try:
        frame, notes = read_upload(file.getvalue())
        base = ui.prices(symbol)
        if base is not None:
            frame, more = merge(base, frame, symbol)
            notes += more
    except DataProblem as problem:
        st.error(f"This file was not used. {problem}")
        st.stop()
    ui.uploads()[symbol] = frame
    st.session_state["upload_done"] = (symbol, notes)
    st.rerun()

if "upload_done" in st.session_state:
    done, notes = st.session_state["upload_done"]
    if done in ui.uploads():
        st.success(f"{done} updated. Pick {done} in the search box above; the models retrain on this data.")
        st.markdown("\n".join(f"- {n}" for n in notes + quality_report(ui.uploads()[done])))
        st.info("The upload lasts for this visit only and nobody else sees it. To keep it, download the file "
                "below and put it in the project's data folder.")
        st.download_button(f"Download {done}.csv", ui.uploads()[done].to_csv(index=False, date_format="%Y-%m-%d"),
                           f"{done}.csv", "text/csv")
        if st.button("Undo this upload"):
            del ui.uploads()[done], st.session_state["upload_done"]
            st.rerun()
