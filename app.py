"""
Eigenfolio — Quant Portfolio Intelligence (entrypoint).

Responsibilities: page config, shared theme, global header/footer and navigation.
Every page lives in ``views/`` and only renders its own content.

Run:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from src import config
from src.ui import navigation as nav
from src.ui.layout import render_footer, render_header
from src.ui.theme import inject_theme

st.set_page_config(page_title=f'{config.APP_NAME} — {config.APP_TAGLINE}', page_icon='📈',
                   layout='wide', initial_sidebar_state='expanded')
inject_theme()

pages = {
    section: [st.Page(p.path, title=p.title, icon=p.icon_md, url_path=p.url_path or None,
                      default=p.default) for p in specs]
    for section, specs in nav.sections().items()
}
current = st.navigation(pages)      # sidebar = navigation links only

render_header()
current.run()
render_footer()
