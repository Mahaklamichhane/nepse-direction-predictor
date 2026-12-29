import streamlit as st

from src import ui
from src.model import LOGISTIC, MODELS, NotEnoughData, best_model, verdict

symbol = st.session_state["symbol"]
data = ui.prices(symbol)
ui.heading("Next trading day")
last, before = data.iloc[-1], data.iloc[-2] if len(data) > 1 else data.iloc[-1]
move = last["close"] / before["close"] - 1
tone, arrow = ("up", "▲") if move > 0 else ("down", "▼") if move < 0 else ("", "●")
facts = (ui.card("Latest close", f"{last['close']:,.2f}",
                 f'<span class="{tone}">{arrow} {move:+.2%}</span> from the previous trading day')
         + ui.card("Last data date", f"{last['date']:%d %b %Y}", f"{len(data):,} days of history"))
try:
    result, tested = ui.predict(data), ui.evaluate(data)
except NotEnoughData as problem:
    ui.html(f'<div class="grid">{facts}</div>')
    st.warning(f"No prediction for {symbol}. {problem}")
    st.stop()

chosen = best_model(tested)
p = result[chosen]
is_up = p > 0.5
ui.html('<div class="grid">' + ui.card(
    f"Prediction for the trading day after {result['date']:%d %b %Y}",
    "▲ UP" if is_up else "▼ NOT UP",
    f'<div class="bar"><i style="width:{p:.0%}"></i></div>Chance of UP {p:.0%} · NOT UP {1 - p:.0%}',
    "up" if is_up else "down", "hero") + facts + "</div>")

check = verdict(tested, chosen)
accuracy = tested.scores.loc[chosen, "accuracy"]
rival = tested.scores.loc[check["rival"], "accuracy"]
comparison = (f"On {len(tested.predictions):,} past days it had not seen, {chosen.lower()} was right "
              f"{accuracy:.1%} of the time. The simple rule \"{check['rival'].lower()}\" was right {rival:.1%}.")
if check["status"] == "loses":
    st.error(f"This model does not beat the simple baselines. {comparison} Treat the prediction as a demo.")
elif check["status"] == "unclear":
    st.warning(f"Slightly ahead of the baselines, but the gap could be luck. {comparison}")
else:
    st.success(f"Ahead of both baselines on past data. {comparison} That may not continue.")

other = next(m for m in MODELS if m != chosen)
st.caption(f"Shown: {chosen.lower()}, the more accurate of the two on past data. "
           f"{other} gives a {result[other]:.0%} chance of UP. "
           "NOT UP means the close falls or stays the same.")
