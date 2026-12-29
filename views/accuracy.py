import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import ui
from src.data import ROOT
from src.model import MODELS, NotEnoughData, verdict

symbol = st.session_state["symbol"]
ui.heading("Model accuracy")
try:
    tested = ui.evaluate(ui.prices(symbol))
except NotEnoughData as problem:
    st.warning(str(problem))
    st.stop()

checks = {name: verdict(tested, name) for name in MODELS}
for name, check in checks.items():
    text = (f"{check['edge'] * 100:+.1f} points against \"{check['rival'].lower()}\" "
            f"(likely range {check['low'] * 100:+.1f} to {check['high'] * 100:+.1f}).")
    if check["status"] == "loses":
        st.error(f"**{name} does not beat the baselines.** {text}")
    elif check["status"] == "unclear":
        st.warning(f"**{name} is slightly ahead, but it could be luck.** {text}")
    else:
        st.success(f"**{name} beats both baselines on past data.** {text}")

folds = tested.folds
st.caption(f"Tested on {len(tested.predictions):,} days, {folds['test_start'].iloc[0]:%b %Y} to "
           f"{folds['test_end'].iloc[-1]:%b %Y}. The models only ever learned from earlier days.")
scores = tested.scores
figure = go.Figure(go.Bar(
    y=scores.index, x=scores["accuracy"], orientation="h", width=.5,
    marker=dict(color=[ui.BLUE if n in MODELS else "#52657b" for n in scores.index], cornerradius=4),
    text=[f"{v:.1%}" for v in scores["accuracy"]], textposition="outside", hovertemplate="%{y}: %{x:.1%}<extra></extra>"))
figure.update_layout(height=260, margin=dict(l=8, r=8, t=36, b=8), paper_bgcolor=ui.CARD, plot_bgcolor=ui.CARD,
                     font=dict(color=ui.TEXT), dragmode=False,
                     title=dict(text="Accuracy: models in blue, baselines in grey", font_size=14))
figure.update_xaxes(range=[0, 1], tickformat=".0%", gridcolor=ui.LINE)
figure.update_yaxes(autorange="reversed", automargin=True)
st.plotly_chart(figure, width="stretch", config={"displayModeBar": False}, key="accuracy")

table = scores.rename(columns={"accuracy": "Accuracy", "precision": "Precision (UP)", "recall": "Recall (UP)",
                               "said_up": "How often it said UP"}).rename_axis("Method")
st.dataframe(table.style.format("{:.1%}", na_rep="never said UP"), width="stretch")
st.caption("Precision: when it said UP, how often it was right. Recall: of all real UP days, how many it caught.")

st.markdown("#### Confusion matrices")
cells = ""
for name, m in tested.matrices.items():
    cells += (f'<div class="card"><b>{name}</b><table class="cm"><tr><th></th><th>Said UP</th><th>Said NOT UP</th></tr>'
              f'<tr><th>Was UP</th><td class="ok">{m[0, 0]:,}</td><td class="no">{m[0, 1]:,}</td></tr>'
              f'<tr><th>Was NOT UP</th><td class="no">{m[1, 0]:,}</td><td class="ok">{m[1, 1]:,}</td></tr></table></div>')
ui.html(f'<div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(290px,1fr))">{cells}</div>')
st.caption("Blue cells are correct answers.")

summary = ROOT / "results" / "summary.csv"
if summary.exists():
    st.markdown("#### Every company, from the saved data")
    st.dataframe(pd.read_csv(summary), hide_index=True, width="stretch")
with st.expander("How the walk-forward test was split"):
    st.dataframe(folds, hide_index=True, width="stretch",
                 column_config={c: st.column_config.DateColumn(c) for c in folds if folds[c].dtype.kind == "M"})
