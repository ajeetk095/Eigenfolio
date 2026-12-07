"""About the developer and the project."""
from __future__ import annotations

import html

import streamlit as st

from src.config import DEVELOPER
from src.ui.components import page_header

page_header('about', title=DEVELOPER['headline'],
            subtitle='Bridging quantitative research and production software.')

c1, c2 = st.columns([2, 1])
with c1:
    st.header('About me')
    st.markdown(DEVELOPER['intro'])
    st.markdown(f"**Career focus:** {DEVELOPER['career_focus']}")
with c2:
    st.header('Achievements')
    for achievement in DEVELOPER['achievements']:
        st.markdown(f'- {achievement}')

st.header('Professional skills')
cols = st.columns(4)
for i, skill in enumerate(DEVELOPER['skills']):
    with cols[i % 4]:
        st.markdown(f'<div class="ef-chip" style="width:100%;justify-content:center;'
                    f'padding:8px 12px">{html.escape(str(skill))}</div>', unsafe_allow_html=True)

st.header('This project')
st.markdown('''
**Eigenfolio** presents a portfolio-management research project through an
interactive Streamlit application: mean-variance optimization, Ledoit–Wolf covariance
denoising, K-Medoids clustering, walk-forward backtesting, a live market simulation on
the NASDAQ and NSE top-100 universes, and a dynamically generated insights engine.
''')
st.header('Get in touch')
b1, b2, b3, b4 = st.columns(4)
b1.link_button('Hire the developer', f"mailto:{DEVELOPER['email']}?subject=Hiring%20Enquiry",
               icon=':material/work:', width='stretch')
b2.link_button('Connect on LinkedIn', DEVELOPER['linkedin'], icon=':material/link:', width='stretch')
b3.link_button('Explore GitHub projects', DEVELOPER['github'], icon=':material/code:', width='stretch')
try:
    b4.page_link('views/contact.py', label='Contact form', icon=':material/mail:', width='stretch')
except st.errors.StreamlitPageNotFoundError:      # page not registered (e.g. rendered standalone)
    b4.link_button('Contact by email', f"mailto:{DEVELOPER['email']}?subject=Project%20Enquiry",
                   icon=':material/mail:', width='stretch')
