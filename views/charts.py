import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from src import ui
from src.data import BIG_MOVE, quality_report

symbol = st.session_state["symbol"]
data = ui.prices(symbol).copy()
ui.heading("Price history")
averages = {"20-day average": (20, ui.AMBER), "50-day average": (50, ui.VIOLET)}
for label, (days, _) in averages.items():
    data[label] = data["close"].rolling(days).mean()
data["jump"] = data["close"].pct_change().abs() > BIG_MOVE

left, right = st.columns([3, 2])
span = left.segmented_control("Period", ["3M", "6M", "1Y", "5Y", "All"], default="1Y") or "1Y"
kind = right.segmented_control("Style", ["Line", "Candles"], default="Line") or "Line"
rows = {"3M": 62, "6M": 125, "1Y": 245, "5Y": 1225, "All": len(data)}[span]
view = data.tail(rows)

figure = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[.74, .26], vertical_spacing=.04)
if kind == "Candles":
    figure.add_trace(go.Candlestick(
        x=view["date"], open=view["open"], high=view["high"], low=view["low"], close=view["close"], name="Price",
        increasing=dict(line=dict(color=ui.UP, width=1.2), fillcolor=ui.CARD),
        decreasing=dict(line=dict(color=ui.DOWN, width=1.2), fillcolor=ui.DOWN)), 1, 1)
else:
    figure.add_trace(go.Scatter(x=view["date"], y=view["close"], name="Close",
                                line=dict(color=ui.BLUE, width=2), hovertemplate="%{y:,.2f}"), 1, 1)
for label, (_, colour) in averages.items():
    figure.add_trace(go.Scatter(x=view["date"], y=view[label], name=label,
                                line=dict(color=colour, width=1.5), hovertemplate="%{y:,.2f}"), 1, 1)
volume = "Turnover (Rs)" if symbol == "NEPSE" else "Volume (shares)"
figure.add_trace(go.Bar(x=view["date"], y=view["volume"], name=volume, marker=dict(color="#52657b", line_width=0),
                        showlegend=False, hovertemplate="%{y:,.0f}"), 2, 1)
figure.update_layout(height=560, margin=dict(l=8, r=8, t=36, b=8), paper_bgcolor=ui.CARD, plot_bgcolor=ui.CARD,
                     font=dict(color=ui.MUTED), hovermode="x unified", dragmode=False, bargap=.15,
                     legend=dict(orientation="h", y=1.07, x=0), xaxis_rangeslider_visible=False,
                     hoverlabel=dict(bgcolor="#1a222d"))
figure.update_xaxes(showgrid=False)
figure.update_yaxes(gridcolor=ui.LINE, zeroline=False)
figure.update_yaxes(title_text=volume, row=2, col=1)
st.plotly_chart(figure, width="stretch", config={"displayModeBar": False}, key="price")
if view["jump"].any():
    st.caption("Large one-day jumps are usually bonus or right shares. Prices are shown as published, "
               "so moving averages bend around those days.")
with st.expander("Data quality: missing and odd values"):
    st.markdown("\n".join(f"- {line}" for line in quality_report(ui.prices(symbol))))
with st.expander("Show as a table"):
    st.dataframe(view.drop(columns="jump").iloc[::-1], hide_index=True, width="stretch",
                 column_config={"date": st.column_config.DateColumn("date")})
