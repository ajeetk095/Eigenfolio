"""Terms of use, privacy and data-source notices."""
from __future__ import annotations

import streamlit as st

from src import config
from src.ui.components import page_header

page_header('legal')

st.header('Terms of use')
st.markdown(f'''
Eigenfolio is an **educational and quantitative research tool**.

- {config.DISCLAIMER}
- Nothing here is an offer, solicitation, investment advice or a trading signal.
- Simulations apply a model to *historical* prices. Past performance does not predict
  future results; Monte Carlo projections are scenarios, not forecasts.
- Simulations use **today's** index constituents for past periods (survivorship bias),
  ignore taxes, market impact, liquidity limits and currency conversion, and apply a
  simple proportional transaction-cost assumption.
- The software is provided under the MIT licence, without warranty of any kind.
''')

st.header('Privacy')
st.markdown('''
- **No accounts, no tracking.** Eigenfolio does not ask for personal information and
  sets no advertising or analytics cookies.
- Your selections (markets, dates, strategy settings), simulation results and the
  notification / activity lists live only in your browser session on the server and
  disappear when the session ends.
- Stock symbols you select are sent to the market-data provider (Yahoo Finance via
  `yfinance`) to download prices. Nothing else is sent.
- Downloads (CSV) are generated on demand and are not stored.
''')

st.header('Data sources and accuracy')
st.markdown(f'''
- **Prices:** {config.DATA_SOURCE_LABEL} Data may be delayed, revised, incomplete or
  temporarily unavailable. Symbols that cannot be downloaded are reported and excluded,
  never invented.
- **Universe lists:** the NASDAQ top-100 and NSE top-100 (NIFTY 100) constituent lists are
  snapshots maintained in `data/universes/`. Index membership changes over time; verify
  against the exchange / index provider before relying on exact membership.
- **Market status** indicators are approximate (exchange holidays are not modelled).
''')
