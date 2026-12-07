"""Overview dashboard: orientation, key numbers, shortcuts, recent activity, insights.

No run buttons, filters or configuration live here — those belong to the feature pages.
"""
from __future__ import annotations

import html

import streamlit as st

from src import config
from src.data.universe import MARKETS, market_status, universe_meta
from src.models.pipeline import metrics_table
from src.models.recommendations import generate_recommendations
from src.ui.components import empty_state, section, stat_card
from src.ui.formatting import pct
from src.ui.navigation import BY_KEY
from src.ui.state import activity, notifications

# ================================================================== hero =====
chips = ''
for key in MARKETS:
    try:
        status = market_status(key)
        label, css = (status['label'], 'open' if status['open'] else 'closed')
    except Exception:  # noqa: BLE001 - a status chip must never break the page
        label, css = MARKETS[key].exchange, 'closed'
    chips += f'<span class="ef-chip {css}">{html.escape(MARKETS[key].exchange)}: {html.escape(str(label))}</span> '

st.markdown(
    f'<div class="ef-hero"><h1>{config.APP_NAME}</h1><p>{config.APP_VALUE_PROP}</p>'
    f'<div style="margin-top:1rem">{chips}</div></div>', unsafe_allow_html=True)
st.page_link('views/live_simulation.py', label='Start a live simulation', icon=':material/rocket_launch:',
             width='content')

# ======================================================= quick overview ======
section('Quick overview', 'Snapshot of the research portfolios (12 US large-caps, computed from Yahoo Finance data).')
result, metrics_ok = None, False
try:
    from src.ui.cache import get_result
    from src.ui.datamode import MODES, get_mode, page_toolbar
    tb = page_toolbar('home', show=('mode', 'sync'), modes=('tested', 'live'))
    result = get_result(force_refresh=tb.sync, mode='live' if get_mode() == 'live' else 'tested')
    st.caption(f'Data mode: **{MODES[get_mode()]}**')
    test = metrics_table(result['metrics'], 'test')
    best = test['Sharpe'].idxmax()
    cols = st.columns(4)
    with cols[0]:
        stat_card('Assets tracked', str(len(config.TICKERS)))
    with cols[1]:
        stat_card('Best out-of-sample Sharpe', f'{test.loc[best, "Sharpe"]:.2f}', best)
    with cols[2]:
        stat_card('Its annual return', pct(test.loc[best, 'Ann. Return']))
    with cols[3]:
        stat_card('Its max drawdown', pct(test.loc[best, 'Max Drawdown']))
    metrics_ok = True
except Exception:  # noqa: BLE001
    empty_state('Market data is not available right now',
                'The key numbers are computed from live Yahoo Finance data and are hidden when the provider '
                'cannot be reached. The feature shortcuts below still work.')

META = universe_meta()
with st.container(border=True):
    st.markdown('**Live simulation universes**')
    u1, u2 = st.columns(2)
    for col, key in zip((u1, u2), MARKETS):
        m = META.get(key, {})
        col.markdown(f'**{MARKETS[key].label}**  \n{html.escape(m.get("definition", ""))}  \n'
                     f'<small>Snapshot as of {html.escape(str(m.get("as_of", "n/a")))}</small>', unsafe_allow_html=True)

# ====================================================== feature access =======
section('Where to go next')
cards = [('Simulations', ['live_simulation', 'market_dashboard']),
         ('Portfolio Analysis', ['portfolio_optimization', 'denoising_clustering']),
         ('Reports', ['investment_insights', 'methodology']),
         ('Analytics', ['backtesting', 'risk_analytics']),
         ('Settings', ['settings'])]
cols = st.columns(len(cards))
for col, (title, keys) in zip(cols, cards):
    with col.container(border=True):
        st.markdown(f'**{title}**')
        for k in keys:
            p = BY_KEY[k]
            st.caption(p.blurb)
            st.page_link(p.path, label=p.title, icon=p.icon_md)

# ===================================================== recent activity =======
section('Recent activity')
from src.ui.components import simulation_summary_card
simulation_summary_card()
acts = activity()
if not acts:
    empty_state('Nothing yet', 'Simulations you run in this session appear here.')
else:
    with st.container(border=True):
        for a in acts[:6]:
            st.markdown(f'**{html.escape(a["title"])}** — {html.escape(a["detail"])}  \n<small>{html.escape(a["time"])}</small>',
                        unsafe_allow_html=True)

# =========================================================== insights ========
section('Insights')
i1, i2 = st.columns(2)
with i1.container(border=True):
    st.markdown('**Alerts**')
    notes = notifications()
    if not notes:
        st.caption('No alerts.')
    for n in notes[:4]:
        st.caption(f'{n["time"]} · {n["text"]}')
with i2.container(border=True):
    st.markdown('**Observations**')
    if result is None or not metrics_ok:
        st.caption('Available when market data loads.')
    else:
        try:
            for r in generate_recommendations(result)[:3]:
                st.markdown(f'- **{r["title"]}** — {r["finding"]}')
        except Exception:  # noqa: BLE001
            st.caption('Observations could not be generated.')
st.caption('Educational research tool — not investment advice. Past performance does not predict future results.')
