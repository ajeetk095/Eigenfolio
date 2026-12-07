"""Global page chrome: header (logo, search, notifications, profile) and footer."""
from __future__ import annotations

import html
from pathlib import Path

import streamlit as st

from .. import __version__, config
from ..data.universe import MARKETS, load_universe, market_status
from . import navigation as nav
from .state import clear_notifications, notifications

LOGO_PATH = Path(__file__).resolve().parents[2] / 'assets' / 'logo.svg'
GITHUB = 'https://github.com/ajeetk095'
LINKEDIN = 'https://www.linkedin.com/in/ajeek095/'


def _logo_svg() -> str:
    try:
        return LOGO_PATH.read_text(encoding='utf-8')
    except OSError:
        return ''


@st.cache_data(show_spinner=False)
def _search_index() -> dict[str, tuple[str, str]]:
    """Label -> (kind, target). Pages first, then every universe stock."""
    index: dict[str, tuple[str, str]] = {}
    for p in nav.PAGES:
        index[f'Page · {p.title}'] = ('page', p.key)
    for key in MARKETS:
        try:
            u = load_universe(key)
        except Exception:  # noqa: BLE001 - search must never break the header
            continue
        for row in u.itertuples():
            index[f'Stock · {row.symbol} — {row.name} ({MARKETS[key].exchange})'] = ('stock', row.yahoo)
    return index


def _on_search() -> None:
    choice = st.session_state.get('ef_search')
    st.session_state['ef_search'] = None          # reset so it never re-fires
    if choice:
        st.session_state['ef_nav_target'] = choice


def _handle_search_navigation() -> None:
    choice = st.session_state.pop('ef_nav_target', None)
    if not choice:
        return
    kind, target = _search_index().get(choice, (None, None))
    if kind == 'page':
        st.switch_page(nav.page(target).path)
    elif kind == 'stock':
        st.session_state['focus_symbol'] = target
        st.switch_page(nav.page('live_simulation').path)


def render_header() -> None:
    """Lightweight, global header — no page-specific controls."""
    st.markdown('<a class="ef-skip" href="#ef-main">Skip to main content</a>',
                unsafe_allow_html=True)
    _handle_search_navigation()
    brand, search, alerts, profile = st.columns([2.2, 3.4, 1, 1], vertical_alignment='center')
    with brand:
        st.markdown(
            f'<div class="ef-brand" role="banner">{_logo_svg()}<div>'
            f'<p class="ef-brand-name">{html.escape(config.APP_NAME)}</p>'
            f'<p class="ef-brand-tag">{html.escape(config.APP_TAGLINE)}</p></div></div>',
            unsafe_allow_html=True)
    with search:
        st.selectbox('Search pages and stocks', options=list(_search_index()), index=None,
                     placeholder='Search pages or stocks…', key='ef_search',
                     label_visibility='collapsed', on_change=_on_search,
                     help='Jump to a page, or pick a NASDAQ / NSE stock to open it in Live Simulation.')
    items = notifications()
    with alerts:
        with st.popover(f'Alerts ({len(items)})' if items else 'Alerts',
                        icon=':material/notifications:', width='stretch'):
            st.markdown('**Markets** (approximate, holidays not modelled)')
            for key in MARKETS:
                s = market_status(key)
                cls = 'open' if s['open'] else 'closed'
                st.markdown(
                    f'<span class="ef-chip {cls}"><span class="ef-dot"></span>'
                    f'{html.escape(s["exchange"])}: {html.escape(str(s["label"]))}</span> '
                    f'<span class="ef-muted">{html.escape(str(s["local_time"]))}</span>', unsafe_allow_html=True)
            st.markdown('**Notifications**')
            if not items:
                st.caption('Nothing new. Simulation results and data issues appear here.')
            for n in items[:8]:
                st.markdown(f'`{n["time"]}` {n["text"]}')
            if items:
                st.button('Clear all', key='ef_clear_alerts', on_click=clear_notifications)
    with profile:
        with st.popover('Profile', icon=':material/account_circle:', width='stretch'):
            st.markdown('**Ajeet Kumar (Xion)**  \nQuant finance · ML · software engineering')
            st.page_link(nav.page('settings').path, label='Settings', icon=':material/settings:')
            st.page_link(nav.page('about').path, label='About the developer', icon=':material/person:')
            st.link_button('GitHub', GITHUB, icon=':material/code:', width='stretch')
            st.link_button('LinkedIn', LINKEDIN, icon=':material/work:', width='stretch')
    st.markdown('<hr class="ef-header-rule"/>', unsafe_allow_html=True)


def render_footer() -> None:
    """Consistent footer with app info, links and the standard disclosure."""
    st.markdown('<hr class="ef-footer-rule"/>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns([2.2, 1.2, 1.2, 1.2])
    with c1:
        st.markdown(
            f'<div class="ef-footer"><b>{html.escape(config.APP_NAME)}</b> '
            f'<span class="ef-chip">v{__version__}</span>'
            f'<p>{html.escape(config.APP_TAGLINE)} — built on the MScFE 652 GWP3 research model.</p>'
            f'<small>© 2026 Ajeet Kumar. Released under the MIT licence.</small></div>',
            unsafe_allow_html=True)
    with c2:
        st.markdown('<div class="ef-footer"><h5>Explore</h5></div>', unsafe_allow_html=True)
        for key in ('home', 'live_simulation', 'portfolio_optimization'):
            p = nav.page(key)
            st.page_link(p.path, label=p.title)
    with c3:
        st.markdown('<div class="ef-footer"><h5>Help &amp; support</h5></div>', unsafe_allow_html=True)
        st.page_link(nav.page('methodology').path, label='Methodology')
        st.link_button('Report an issue', f'{GITHUB}/Eigenfolio/issues', type='tertiary')
        st.link_button('Source code', f'{GITHUB}/Eigenfolio', type='tertiary')
    with c4:
        st.markdown('<div class="ef-footer"><h5>Legal</h5></div>', unsafe_allow_html=True)
        st.page_link(nav.page('legal').path, label='Terms & Privacy')
        st.page_link(nav.page('about').path, label='About')
        st.page_link(nav.page('contact').path, label='Contact')
    with st.expander('Important information'):
        st.caption(config.DISCLAIMER)
        st.caption('Market data is delayed / end-of-day and may be unavailable. Simulations use '
                   'historical data and today’s index constituents (survivorship bias); results '
                   'are estimates, not forecasts or trading signals.')
