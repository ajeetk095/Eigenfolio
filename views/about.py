"""About the developer and the project."""
from __future__ import annotations

import logging

import streamlit as st

from src.config import DEVELOPER
from src.contact import mail_settings, send_contact_email
from src.ui.components import page_header

logger = logging.getLogger(__name__)


def _send_contact_form() -> None:
    """Form callback: send email and clear fields only after successful delivery."""
    name = st.session_state.get('contact_name', '')
    email = st.session_state.get('contact_email', '')
    subject = st.session_state.get('contact_subject', '')
    message = st.session_state.get('contact_message', '')

    try:
        settings = mail_settings(st.secrets)
        if not settings['sender'] or not settings['password']:
            st.session_state['contact_status'] = ('error',
                'Email is not configured yet. Please use the email link below instead.')
            return
        send_contact_email(name, email, subject, message, settings['sender'],
                          settings['password'], settings['recipient'])
    except ValueError as exc:
        st.session_state['contact_status'] = ('error', str(exc))
        return
    except Exception:
        # Do not expose SMTP responses, credentials, or internal exception details.
        logger.exception('Contact form email delivery failed.')
        st.session_state['contact_status'] = ('error',
            'Your message could not be sent. Please try again or use the email link below.')
        return

    for key in ('contact_name', 'contact_email', 'contact_subject', 'contact_message'):
        st.session_state[key] = ''
    st.session_state['contact_status'] = ('success', 'Thanks — your message has been sent.')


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
                    f'padding:8px 12px">{skill}</div>', unsafe_allow_html=True)

st.header('This project')
st.markdown('''
**Eigenfolio** presents a portfolio-management research project through an
interactive Streamlit application: mean-variance optimization, Ledoit–Wolf covariance
denoising, K-Medoids clustering, walk-forward backtesting, a live market simulation on
the NASDAQ and NSE top-100 universes, and a dynamically generated insights engine.
''')
st.header('Get in touch')
b1, b2, b3 = st.columns(3)
b1.link_button('Hire the developer', f"mailto:{DEVELOPER['email']}?subject=Hiring%20Enquiry",
               icon=':material/work:', width='stretch')
b2.link_button('Connect on LinkedIn', DEVELOPER['linkedin'], icon=':material/link:', width='stretch')
b3.link_button('Explore GitHub projects', DEVELOPER['github'], icon=':material/code:', width='stretch')

st.subheader('Send a message')
st.caption('Fill out the form and your message will be emailed directly to the developer.')
with st.form('developer_contact_form'):
    st.text_input('Name', key='contact_name', max_chars=120)
    st.text_input('Email', key='contact_email', max_chars=254)
    st.text_input('Subject', key='contact_subject', max_chars=180)
    st.text_area('Message', key='contact_message', max_chars=10000, height=160)
    st.form_submit_button('Send message', icon=':material/send:', type='primary',
                          on_click=_send_contact_form)

status = st.session_state.get('contact_status')
if status:
    level, text = status
    (st.success if level == 'success' else st.error)(text)

st.caption(f'Or email directly: {DEVELOPER["email"]}')
