"""
Reusable Streamlit building blocks: page header, filter panel, KPI cards, empty and
error states, chart wrapper, data-provenance bar, refresh control.
"""
from __future__ import annotations

import html
from contextlib import contextmanager

import streamlit as st

from . import navigation as nav
from .cache import get_result, sync_models


# ---------------------------------------------------------------- structure --
def page_header(page_key: str, title: str | None = None, subtitle: str | None = None) -> None:
    """Breadcrumbs + title + subtitle, identical on every page."""
    spec = nav.page(page_key)
    title = title or spec.title
    subtitle = subtitle if subtitle is not None else spec.blurb
    crumbs = ['<a href="/">Home</a>']
    if spec.key != 'home':
        crumbs.append(html.escape(spec.section))
        crumbs.append(f'<span aria-current="page">{html.escape(spec.title)}</span>')
    else:
        crumbs = ['<span aria-current="page">Home</span>']
    st.markdown(
        f'<div id="ef-main" tabindex="-1">'
        f'<nav class="ef-crumbs" aria-label="Breadcrumb">{" › ".join(crumbs)}</nav>'
        f'<h1 class="ef-page-title">{html.escape(title)}</h1>'
        f'<p class="ef-page-sub">{html.escape(subtitle)}</p></div>',
        unsafe_allow_html=True)


def section(title: str, caption: str | None = None) -> None:
    st.subheader(title)
    if caption:
        st.caption(caption)


@contextmanager
def filter_panel(title: str = 'Filters', caption: str | None = None):
    """Bordered panel for page-specific controls (never the sidebar)."""
    with st.container(border=True):
        st.markdown(f'**{title}**')
        if caption:
            st.caption(caption)
        yield


def show_chart(fig, key: str | None = None, height: int | None = None) -> None:
    """Render a Plotly figure with the shared template (not Streamlit's theme override)."""
    if height:
        fig.update_layout(height=height)
    st.plotly_chart(fig, width='stretch', theme=None, key=key,
                    config={'displaylogo': False, 'responsive': True})


def empty_state(title: str, body: str) -> None:
    st.markdown(
        f'<div class="ef-empty" role="status"><h4>{html.escape(title)}</h4>'
        f'<p>{html.escape(body)}</p></div>', unsafe_allow_html=True)


def error_state(title: str, exc: Exception | str, hint: str | None = None) -> None:
    st.error(f'**{title}** {exc}')
    if hint:
        st.info(hint)


def stat_card(label: str, value: str, delta: str | None = None, help: str | None = None) -> None:
    st.metric(label, value, delta, help=help, border=True)


# -------------------------------------------------------------- data status --
def metric_tooltip(name: str, definition: str, why: str, how: str, limit: str) -> None:
    st.markdown(f'**{name}**')
    with st.expander('What does this mean?'):
        st.markdown(f'- **Definition:** {definition}\n- **Why it matters:** {why}\n'
                    f'- **How to read it:** {how}\n- **Limitations:** {limit}')


def data_freshness_bar(result) -> None:
    """Show data provenance for model or history payloads, accepting either schema."""
    source = result.get('data_source') or result.get('source') or 'Unknown source'
    fetched_at = result.get('fetched_at') or 'unknown'
    validation = result.get('validation') or {}
    first_date = validation.get('first_date', '—')
    last_date = validation.get('last_date', '—')
    n_days = validation.get('n_days', '—')
    st.caption(f'Data source: {source} · Retrieved: {fetched_at} (UTC) · '
               f'Coverage: {first_date} → {last_date} ({n_days} trading days). '
               'Delayed / end-of-day data — not tick-by-tick real-time.')


def refresh_button(container=None, key: str = 'refresh') -> bool:
    """User-triggered cache bypass. Returns True on the run after a click.

    Yahoo Finance responses normally remain cached for two hours. On click the
    Streamlit model-result cache is cleared and the caller passes the returned
    True to its fetchers so provider caches are bypassed too.
    """
    holder = container if container is not None else st
    clicked = holder.button(
        'Sync latest market data', icon=':material/refresh:', key=f'ef_{key}', type='primary',
        help='Bypass the two-hour Yahoo Finance cache and fetch again now. '
             'Data availability and quote delay depend on Yahoo Finance.')
    if clicked:
        sync_models()
    return clicked


def constraint_check_pills(result) -> None:
    ok_all = all(all(v[k] for k in ('sum_to_one', 'no_shorts', 'cap_respected'))
                 for v in result['constraint_checks'].values())
    if ok_all:
        st.success('Constraint check passed: all portfolios sum to 100%, '
                   'no short selling, no asset above the 15% cap.')
    else:
        failed = {n: v for n, v in result['constraint_checks'].items()
                  if not all(v[k] for k in ('sum_to_one', 'no_shorts', 'cap_respected'))}
        st.error(f'Constraint check FAILED for: {list(failed)} — '
                 'official results are not displayed when constraints are violated.')


def load_model_result(refresh: bool = False):
    """Fetch the cached model result; show a friendly error and return None on failure."""
    try:
        return get_result(force_refresh=refresh)
    except Exception as exc:  # noqa: BLE001
        error_state('Market data could not be loaded:', exc,
                    'This application computes every result from live Yahoo Finance data. '
                    'When the provider is unreachable, nothing is displayed rather than '
                    'showing stale or invented numbers. Press Sync or try again later.')
        return None


def simulation_summary_card(title: str = 'Latest simulation') -> None:
    """Headline of the last Live Simulation run (updates automatically after each run)."""
    from .state import sim_summary
    sm = sim_summary()
    with st.container(border=True):
        st.markdown(f'**{html.escape(title)}**')
        if not sm:
            st.caption('No simulation yet. Run one on the Live Simulation page and its results appear here.')
            return
        st.caption(f'{sm["title"]} · {sm["period"]} · {sm["n"]} instruments · base {sm["base"]} · '
                   f'{sm["mode"]} · {sm["at"]}')
        c = st.columns(4)
        c[0].metric('Total return', f'{sm["total_return"]:+.1%}')
        c[1].metric('Sharpe', f'{sm["sharpe"]:.2f}')
        c[2].metric('Max drawdown', f'{sm["max_drawdown"]:.1%}')
        c[3].metric('Volatility', f'{sm["vol"]:.1%}')
        if sm.get('top'):
            st.caption('Top holdings: ' + ', '.join(f'{k} {v:.0%}' for k, v in sm['top']))
        if sm.get('data') == 'demo':
            st.caption('Based on synthetic demo data.')
