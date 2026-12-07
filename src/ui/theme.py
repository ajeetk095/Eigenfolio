"""
Design system: colour tokens, spacing scale, typography, component styles.

One stylesheet is injected from ``app.py`` on every run, so every page shares the
same spacing, type scale, buttons, cards, shadows and radii. Charts pick up the
same palette through the Plotly template registered here.

Contrast: body text #0d1b2a and muted text #475569 on white are ≥ 7:1; the brand
colour #1b4965 on white is ≈ 9.6:1 (WCAG AAA for normal text).
"""
from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

COLORS = {
    'ink': '#0d1b2a',
    'muted': '#475569',
    'brand': '#1b4965',
    'brand_dark': '#0d1b2a',
    'accent': '#2c7da0',
    'accent_light': '#8fd3f4',
    'surface': '#ffffff',
    'surface_alt': '#f3f7fb',
    'border': '#d6e0ea',
    'positive': '#1a7f4b',
    'negative': '#b42318',
    'warning': '#b54708',
    'info': '#175cd3',
}

# Colour-blind-safe (Okabe–Ito based) chart palette.
CHART_COLORWAY = ['#1b4965', '#e69f00', '#009e73', '#cc79a7',
                  '#56b4e9', '#d55e00', '#0072b2', '#6b7280']
STRATEGY_COLOR = '#1b4965'
BENCHMARK_COLOR = '#6b7280'

SPACING = {'xs': '4px', 'sm': '8px', 'md': '16px', 'lg': '24px', 'xl': '32px'}
RADIUS = {'sm': '8px', 'md': '12px', 'lg': '16px'}
CONTENT_MAX_WIDTH = '1240px'

TEMPLATE_NAME = 'eigenfolio'


def register_plotly_template() -> str:
    """Register (idempotently) and return the shared Plotly template name."""
    if TEMPLATE_NAME not in pio.templates:
        pio.templates[TEMPLATE_NAME] = go.layout.Template(layout=go.Layout(
            colorway=CHART_COLORWAY,
            font=dict(family='Inter, system-ui, -apple-system, Segoe UI, sans-serif',
                      size=13, color=COLORS['ink']),
            paper_bgcolor='rgba(0,0,0,0)',
            plot_bgcolor='rgba(0,0,0,0)',
            title=dict(font=dict(size=16, color=COLORS['ink']), x=0.0, xanchor='left'),
            margin=dict(l=48, r=24, t=64, b=48),
            xaxis=dict(gridcolor='#e6edf4', linecolor='#c3cfdb', zerolinecolor='#c3cfdb',
                       title=dict(font=dict(size=12, color=COLORS['muted']))),
            yaxis=dict(gridcolor='#e6edf4', linecolor='#c3cfdb', zerolinecolor='#c3cfdb',
                       title=dict(font=dict(size=12, color=COLORS['muted']))),
            legend=dict(orientation='h', yanchor='bottom', y=1.02, x=0,
                        font=dict(size=12)),
            hoverlabel=dict(bgcolor='white', font=dict(color=COLORS['ink'])),
        ))
    return TEMPLATE_NAME


def stylesheet() -> str:
    c, s, r = COLORS, SPACING, RADIUS
    return f"""
<style>
:root {{
  --ef-ink:{c['ink']}; --ef-muted:{c['muted']}; --ef-brand:{c['brand']};
  --ef-accent:{c['accent']}; --ef-surface:{c['surface']}; --ef-alt:{c['surface_alt']};
  --ef-border:{c['border']}; --ef-pos:{c['positive']}; --ef-neg:{c['negative']};
  --ef-warn:{c['warning']}; --ef-info:{c['info']};
  --ef-r-sm:{r['sm']}; --ef-r-md:{r['md']}; --ef-r-lg:{r['lg']};
  --ef-s-xs:{s['xs']}; --ef-s-sm:{s['sm']}; --ef-s-md:{s['md']}; --ef-s-lg:{s['lg']}; --ef-s-xl:{s['xl']};
  --ef-shadow-sm:0 1px 2px rgba(13,27,42,.06);
  --ef-shadow-md:0 4px 14px rgba(13,27,42,.08);
}}

/* ---- layout grid: one content width and rhythm for every page ---- */
.block-container {{ max-width:{CONTENT_MAX_WIDTH}; padding:var(--ef-s-lg) var(--ef-s-lg) var(--ef-s-xl); }}
[data-testid="stVerticalBlock"] {{ gap:var(--ef-s-md); }}

/* ---- typography scale ---- */
html, body, [class*="css"] {{ font-family:Inter, system-ui, -apple-system, "Segoe UI", sans-serif; }}
h1 {{ font-size:2rem; line-height:1.2; font-weight:750; letter-spacing:-.01em; color:var(--ef-ink); }}
h2 {{ font-size:1.5rem; line-height:1.25; font-weight:700; color:var(--ef-ink); }}
h3 {{ font-size:1.2rem; line-height:1.3; font-weight:650; color:var(--ef-ink); }}
h4 {{ font-size:1.05rem; font-weight:650; }}
.ef-muted {{ color:var(--ef-muted); }}
.ef-kicker {{ text-transform:uppercase; letter-spacing:.08em; font-size:.75rem; font-weight:700; color:var(--ef-accent); margin:0; }}

/* ---- accessibility ---- */
:focus-visible {{ outline:3px solid var(--ef-accent) !important; outline-offset:2px; border-radius:4px; }}
.ef-skip {{ position:absolute; left:-9999px; top:0; background:var(--ef-brand); color:#fff; padding:8px 14px; z-index:1000; border-radius:0 0 8px 0; }}
.ef-skip:focus {{ left:0; }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation:none !important; transition:none !important; }} }}

/* ---- buttons: one shape, weight and touch-target size ---- */
.stButton > button, .stDownloadButton > button, .stLinkButton > a,
[data-testid="stFormSubmitButton"] > button {{
  border-radius:var(--ef-r-sm); font-weight:650; min-height:2.6rem; box-shadow:var(--ef-shadow-sm);
}}
.stButton > button[kind="primary"], [data-testid="stFormSubmitButton"] > button[kind="primaryFormSubmit"] {{
  background:var(--ef-brand); border-color:var(--ef-brand); color:#fff;
}}
.stButton > button[kind="primary"]:hover {{ background:#133a52; border-color:#133a52; }}

/* ---- cards: bordered containers + metrics share radius and shadow ---- */
[data-testid="stVerticalBlockBorderWrapper"] {{
  border-radius:var(--ef-r-md) !important; border-color:var(--ef-border) !important;
  box-shadow:var(--ef-shadow-sm); background:var(--ef-surface);
}}
[data-testid="stMetric"] {{ background:var(--ef-surface); border-radius:var(--ef-r-md); }}
[data-testid="stMetricLabel"] {{ color:var(--ef-muted); font-weight:600; }}
[data-testid="stMetricValue"] {{ font-weight:750; color:var(--ef-ink); }}
[data-testid="stDataFrame"] {{ border-radius:var(--ef-r-sm); }}

/* ---- polish layer (CSS only: no content or behaviour changes) ---- */
[data-testid="stTabs"] [role="tablist"] {{ gap:var(--ef-s-xs); border-bottom:1px solid var(--ef-border); }}
[data-testid="stTabs"] [role="tab"] {{ font-weight:650; padding:10px 14px; border-radius:var(--ef-r-sm) var(--ef-r-sm) 0 0; }}
[data-testid="stTabs"] [role="tab"][aria-selected="true"] {{ color:var(--ef-brand); background:var(--ef-alt); }}
[data-testid="stTabs"] [role="tab"]:hover {{ background:var(--ef-alt); }}
[data-testid="stMetric"] {{ padding:2px 2px; }}
[data-testid="stMetric"][class*="border"], div:has(> [data-testid="stMetric"]) {{ transition:box-shadow .15s; }}
[data-testid="stExpander"] details {{ border-radius:var(--ef-r-md); border-color:var(--ef-border); background:var(--ef-surface); }}
[data-testid="stExpander"] summary {{ font-weight:650; }}
[data-testid="stDataFrame"], [data-testid="stTable"] {{ border:1px solid var(--ef-border); border-radius:var(--ef-r-sm); overflow:hidden; }}
[data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="textarea"], [data-testid="stDateInput"] > div {{ border-radius:var(--ef-r-sm) !important; }}
[data-testid="stSegmentedControl"] button[aria-checked="true"], [data-testid="stSegmentedControl"] [aria-pressed="true"] {{ font-weight:700; }}
[data-testid="stProgress"] > div > div > div {{ background:linear-gradient(90deg,var(--ef-brand),var(--ef-accent)); }}
[data-testid="stSidebar"] [data-testid="stSidebarNav"] a, [data-testid="stSidebarNavLink"] {{ border-radius:var(--ef-r-sm); transition:background .12s; }}
[data-testid="stSidebarNavLink"]:hover {{ background:rgba(27,73,101,.10); }}
[data-testid="stAlert"] {{ border-radius:var(--ef-r-md); }}
.stButton > button:hover, .stDownloadButton > button:hover {{ box-shadow:var(--ef-shadow-md); transform:translateY(-1px); }}
.stButton > button, .stDownloadButton > button {{ transition:box-shadow .12s, transform .12s, background .12s; }}
.stButton > button:active {{ transform:none; }}
[data-testid="stCaptionContainer"] {{ line-height:1.45; }}
.st-key-sim_runbar {{ background:linear-gradient(180deg,#fff,var(--ef-alt)); box-shadow:var(--ef-shadow-sm); }}
h2 a, h3 a {{ display:none; }}

/* ---- header ---- */
.ef-brand {{ display:flex; align-items:center; gap:12px; min-height:44px; }}
.ef-brand img, .ef-brand svg {{ width:40px; height:40px; flex:none; }}
.ef-brand-name {{ font-size:1.25rem; font-weight:800; color:var(--ef-ink); line-height:1.1; margin:0; }}
.ef-brand-tag {{ font-size:.78rem; color:var(--ef-muted); margin:0; }}
.ef-header-rule {{ border:0; border-top:1px solid var(--ef-border); margin:var(--ef-s-sm) 0 var(--ef-s-md); }}

/* ---- breadcrumbs + page header ---- */
.ef-crumbs {{ font-size:.82rem; color:var(--ef-muted); margin:0 0 4px; }}
.ef-crumbs a {{ color:var(--ef-muted); text-decoration:none; }}
.ef-crumbs [aria-current="page"] {{ color:var(--ef-ink); font-weight:650; }}
.ef-page-title {{ margin:0 0 4px; font-size:2rem; font-weight:750; letter-spacing:-.01em; }}
.ef-page-sub {{ color:var(--ef-muted); margin:0 0 var(--ef-s-sm); max-width:70ch; }}

/* ---- hero ---- */
.ef-hero {{ background:linear-gradient(120deg,#0d1b2a 0%,#1b4965 60%,#2c7da0 100%);
  color:#fff; border-radius:var(--ef-r-lg); padding:var(--ef-s-xl) var(--ef-s-xl); box-shadow:var(--ef-shadow-md); }}
.ef-hero h1 {{ color:#fff; margin:0 0 var(--ef-s-sm); font-size:2.4rem; }}
.ef-hero p {{ color:#dbe9f4; margin:0; font-size:1.08rem; max-width:62ch; }}
.ef-stat-row {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(140px,1fr)); gap:var(--ef-s-md); margin-top:var(--ef-s-lg); }}
.ef-stat {{ background:rgba(255,255,255,.12); border:1px solid rgba(255,255,255,.22); border-radius:var(--ef-r-md); padding:12px 14px; }}
.ef-stat b {{ display:block; font-size:1.55rem; line-height:1.1; color:#fff; }}
.ef-stat span {{ font-size:.82rem; color:#cfe3f1; }}

/* ---- chips / badges ---- */
.ef-chip {{ display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px;
  font-size:.8rem; font-weight:650; border:1px solid var(--ef-border); background:var(--ef-alt); color:var(--ef-ink); }}
.ef-chip.open {{ background:#e8f6ee; border-color:#b7e1c8; color:#14613a; }}
.ef-chip.closed {{ background:#f3f4f6; border-color:#d9dde3; color:#374151; }}
.ef-dot {{ width:8px; height:8px; border-radius:50%; background:currentColor; display:inline-block; }}

/* ---- empty / status states ---- */
.ef-empty {{ text-align:center; padding:var(--ef-s-xl) var(--ef-s-md); border:1px dashed var(--ef-border);
  border-radius:var(--ef-r-md); background:var(--ef-alt); }}
.ef-empty h4 {{ margin:0 0 var(--ef-s-xs); }}
.ef-empty p {{ margin:0; color:var(--ef-muted); }}

/* ---- footer ---- */
.ef-footer-rule {{ border:0; border-top:1px solid var(--ef-border); margin:var(--ef-s-xl) 0 var(--ef-s-md); }}
.ef-footer h5 {{ font-size:.8rem; text-transform:uppercase; letter-spacing:.07em; color:var(--ef-muted); margin:0 0 var(--ef-s-sm); }}
.ef-footer small, .ef-footer p {{ color:var(--ef-muted); font-size:.85rem; }}

/* ---- responsive: tablet and phone ---- */
@media (max-width: 992px) {{
  .block-container {{ padding:var(--ef-s-md) var(--ef-s-md) var(--ef-s-lg); }}
  .ef-hero {{ padding:var(--ef-s-lg); }}
  .ef-hero h1 {{ font-size:2rem; }}
}}
@media (max-width: 640px) {{
  h1, .ef-page-title {{ font-size:1.6rem; }}
  .ef-hero h1 {{ font-size:1.7rem; }}
  .ef-brand-tag {{ display:none; }}
  .block-container {{ padding:var(--ef-s-sm) var(--ef-s-md) var(--ef-s-lg); }}
}}
</style>
"""


def inject_theme() -> None:
    """Inject the shared stylesheet and register the chart template."""
    import streamlit as st
    register_plotly_template()
    st.markdown(stylesheet(), unsafe_allow_html=True)
