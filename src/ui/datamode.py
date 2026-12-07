"""Data-mode switch and the per-page toolbar.

Modes
-----
* ``tested`` (default) — the reproducible reference run: fixed assignment windows, bundled
  universes, published figures as the fallback when a provider is down.
* ``live``   — same methods on the latest available data.
* ``both``   — live and tested side by side (headline comparison; the page body shows the
  view chosen with the "View" control).

The toolbar gives every page the same, predictable controls; each page enables the ones that make
sense for it: Refresh (re-render with cached data), Sync (bypass caches and fetch again), Reset
(controls back to initial values), Clear (remove the page's results), Defaults (apply the saved
defaults from Settings).
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import streamlit as st

from .. import config
from ..models.pipeline import metrics_table
from .cache import get_result, sync_models
from .components import data_freshness_bar, error_state
from .prefs import DEFAULTS, apply_defaults, get_pref

MODES = {'tested': 'Tested (reference)', 'live': 'Live (latest)', 'both': 'Both (compare)'}
SHORT = {'tested': 'Tested', 'live': 'Live', 'both': 'Both'}
MODE_HELP = ('Tested = reproducible reference run (fixed windows, bundled universes). '
             'Live = same methods on the latest data. Both = side-by-side comparison.')


def get_mode() -> str:
    m = st.session_state.get('ef_mode', 'tested')
    return m if m in MODES else 'tested'


def set_mode(mode: str) -> None:
    st.session_state['ef_mode'] = mode if mode in MODES else 'tested'


def celebrate_enabled() -> bool:
    return bool(st.session_state.get('ef_celebrate', False))


def celebrate(force: bool = False) -> None:
    """Balloons on a successful sync / simulation when the user turned celebrations on."""
    if force or celebrate_enabled():
        st.balloons()


@dataclass(frozen=True)
class Toolbar:
    mode: str
    refresh: bool
    sync: bool


def _drop_keys(prefixes: tuple[str, ...], exact: tuple[str, ...] = ()) -> int:
    doomed = [k for k in list(st.session_state.keys())
              if k in exact or any(str(k).startswith(p) for p in prefixes)]
    for k in doomed:
        del st.session_state[k]
    return len(doomed)


def page_toolbar(page_key: str, *, show: tuple[str, ...] = ('mode', 'refresh', 'sync', 'reset'),
                 prefixes: tuple[str, ...] = (), clear_keys: tuple[str, ...] = (),
                 modes: tuple[str, ...] = ('tested', 'live', 'both')) -> Toolbar:
    """Render the toolbar; returns what the user asked for on this run."""
    mode = get_mode()
    if mode not in modes:           # this page cannot show the stored mode; show the first it can,
        mode = modes[0]             # without overwriting the user's choice for other pages

    def _set_mode_cb() -> None:
        set_mode(st.session_state.get(f'ef_mode_{page_key}', 'tested'))

    def _refresh_cb() -> None:
        st.session_state['ef_refresh_flag'] = True

    def _sync_cb() -> None:
        sync_models()
        st.session_state['ef_force_fresh'] = True

    def _reset_cb() -> None:
        _drop_keys(prefixes)
        st.toast('Controls reset to their initial values.', icon=':material/restart_alt:')

    def _clear_cb() -> None:
        _drop_keys((), tuple(clear_keys))
        st.toast('Results cleared.', icon=':material/delete_sweep:')

    def _defaults_cb() -> None:
        _drop_keys(prefixes)
        apply_defaults()
        st.toast('Saved defaults applied.', icon=':material/tune:')

    with st.container(border=True):
        cols = st.columns([2.4, 1, 1, 1, 1, 1], vertical_alignment='bottom')
        i = 0
        if 'mode' in show:
            with cols[0]:
                st.segmented_control('Data mode', [m for m in MODES if m in modes], default=mode,
                                     format_func=SHORT.get, key=f'ef_mode_{page_key}',
                                     on_change=_set_mode_cb, help=MODE_HELP, selection_mode='single')
        for name, label, icon, cb, help_ in (
                ('refresh', 'Refresh', ':material/autorenew:', _refresh_cb,
                 'Re-render this page using cached data.'),
                ('sync', 'Sync', ':material/sync:', _sync_cb,
                 'Bypass the caches and fetch the latest data now.'),
                ('reset', 'Reset', ':material/restart_alt:', _reset_cb,
                 'Put this page’s controls back to their initial values.'),
                ('clear', 'Clear', ':material/delete_sweep:', _clear_cb,
                 'Remove the results shown on this page.'),
                ('defaults', 'Defaults', ':material/tune:', _defaults_cb,
                 'Apply the defaults saved in Settings.')):
            if name in show:
                i += 1
                cols[i].button(label, icon=icon, key=f'ef_{name}_{page_key}', on_click=cb,
                               help=help_, width='stretch')
    mode = get_mode()
    fresh = bool(st.session_state.pop('ef_force_fresh', False))
    if fresh:
        celebrate()
    return Toolbar(mode=mode if mode in modes else modes[0], refresh=bool(st.session_state.pop('ef_refresh_flag', False)), sync=fresh)


# ------------------------------------------------------------ model results --
def reference_fallback(reason: object) -> None:
    """Published figures shown — clearly labelled — when the provider cannot be reached."""
    error_state('Live recomputation is unavailable:', reason,
                'The published reference figures below are static (from the assignment report). '
                'They are not recomputed and are not market prices. They use the report\'s original '
                'conventions (sqrt(252)-scaled CVaR, notebook Sortino), so they are not directly '
                'comparable with the corrected live figures.')
    rows = {m: p['test'] for m, p in config.REPORT_RESULTS.items()}
    st.markdown('**Published out-of-sample results (static, not recomputed)**')
    st.dataframe(pd.DataFrame(rows).T, width='stretch')


def _headline(result: dict) -> pd.DataFrame:
    t = metrics_table(result['metrics'], 'test')
    return t[['Ann. Return', 'Ann. Vol', 'Sharpe', 'Max Drawdown']]


def model_result(tb: Toolbar):
    """The model result for the current mode (stops the page with a clear message on failure)."""
    mode = tb.mode
    fresh = tb.sync

    def load(m: str):
        return get_result(force_refresh=fresh, mode=m)

    try:
        if mode == 'both':
            got, errors = {}, {}
            for m in ('tested', 'live'):
                try:
                    got[m] = load(m)
                except Exception as exc:  # noqa: BLE001
                    errors[m] = exc
            if not got:
                raise errors['tested']
            for m, exc in errors.items():
                st.warning(f'The {MODES[m]} run is unavailable ({exc}); showing the other one only.')
            if len(got) == 2:
                tested, live = got['tested'], got['live']
                view = st.segmented_control('View', ['tested', 'live'], default='tested', key='ef_both_view',
                                            format_func=lambda k: MODES[k]) or 'tested'
                with st.expander('Tested vs live — out-of-sample headline metrics', expanded=True):
                    a, b = _headline(tested), _headline(live)
                    out = a.join(b, lsuffix=' · tested', rsuffix=' · live')
                    st.dataframe(out.style.format('{:.3f}'), width='stretch')
                    st.caption(f"Tested window {tested['windows']['test'][0]} → {tested['windows']['test'][1]} · "
                               f"Live window {live['windows']['test'][0]} → {live['windows']['test'][1]}")
                result = tested if view == 'tested' else live
            else:
                result = next(iter(got.values()))
        else:
            result = load(mode)
    except Exception as exc:  # noqa: BLE001 - never leave the page blank
        if mode == 'live':
            error_state('Live model results unavailable:', exc,
                        'Nothing is invented when data is missing. Switch to Tested mode or press Sync '
                        'once the provider recovers.')
        else:
            reference_fallback(exc)
        st.stop()
    label = MODES['live' if result.get('mode') == 'live' else 'tested']
    st.caption(f'View: **{label}** · training {result["windows"]["train"][0]} → {result["windows"]["train"][1]}'
               f' · test {result["windows"]["test"][0]} → {result["windows"]["test"][1]}')
    data_freshness_bar(result)
    return result


__all__ = ['MODES', 'Toolbar', 'page_toolbar', 'model_result', 'get_mode', 'set_mode', 'celebrate',
           'celebrate_enabled', 'reference_fallback', 'DEFAULTS', 'get_pref']
