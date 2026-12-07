"""Contact form: name, email, subject, message; clears itself after a successful send."""
from __future__ import annotations

import time

import streamlit as st

from src import contact
from src.config import DEVELOPER
from src.ui.components import page_header

FIELDS = ('contact_name', 'contact_email', 'contact_subject', 'contact_message')
MAX = {'name': contact.MAX_NAME, 'subject': contact.MAX_SUBJECT}

page_header('contact', title='Contact',
            subtitle='Send a message — it is delivered straight to the developer’s inbox.')


def _submit() -> None:
    """Runs before the rerun, so the widgets can be cleared safely on success."""
    ss = st.session_state
    ss.pop('contact_result', None)
    if ss.get('contact_website'):                 # honeypot: bots fill hidden fields
        ss['contact_result'] = ('success', 'Thank you! Your message has been sent.')
        return
    wait = contact.SESSION_COOLDOWN_S - (time.monotonic() - ss.get('contact_last_sent', -1e9))
    if wait > 0:
        ss['contact_result'] = ('error', f'Please wait {int(wait) + 1} seconds before sending another message.')
        return
    values = [ss.get(k, '') for k in FIELDS]
    errors = contact.validate(*values)
    if errors:
        ss['contact_result'] = ('error', 'Please fix: ' + ' '.join(errors.values()))
        return
    try:
        contact.send_message(*values)
    except contact.ContactError as exc:
        ss['contact_result'] = ('error', str(exc))
        return
    ss['contact_last_sent'] = time.monotonic()
    for k in FIELDS:                              # auto-clear every field for the next message
        ss[k] = ''
    ss['contact_result'] = ('success', 'Thank you! Your message has been sent. You can write another one below.')


configured = contact.load_config() is not None
form_col, info_col = st.columns([2, 1])
with form_col:
    with st.form('contact_form', clear_on_submit=False, border=True):
        st.text_input('Your name', key='contact_name', max_chars=MAX['name'], placeholder='Jane Doe')
        st.text_input('Your email', key='contact_email', max_chars=254, placeholder='jane@example.com',
                      help='Used only so the developer can reply to you.')
        st.text_input('Subject', key='contact_subject', max_chars=MAX['subject'],
                      placeholder='What is this about?')
        st.text_area('Message', key='contact_message', max_chars=contact.MAX_MESSAGE, height=200,
                     placeholder='Write your message here…')
        # honeypot (kept invisible with CSS; humans never see or fill it)
        st.text_input('Website', key='contact_website', label_visibility='collapsed')
        st.form_submit_button('Send message', type='primary', icon=':material/send:',
                              on_click=_submit, disabled=not configured, width='stretch')
    result = st.session_state.get('contact_result')
    if result:
        (st.success if result[0] == 'success' else st.error)(result[1],
                                                             icon=':material/check_circle:'
                                                             if result[0] == 'success' else ':material/error:')
    if not configured:
        st.warning('The contact form is not available on this server yet (email settings are not configured). '
                   f'You can email {DEVELOPER["email"]} directly.', icon=':material/mail:')
with info_col:
    st.markdown('**Other ways to reach me**')
    st.link_button('Email directly', f"mailto:{DEVELOPER['email']}", icon=':material/mail:', width='stretch')
    st.caption('Your message and email address are used only to reply to you and are not stored by the app.')

st.markdown('<style>.st-key-contact_website{position:absolute;left:-9999px;height:0;overflow:hidden}</style>',
            unsafe_allow_html=True)
