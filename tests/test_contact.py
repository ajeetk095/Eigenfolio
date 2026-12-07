"""Contact form: validation, header-injection safety, SMTP delivery (faked) and auto-clear."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src import contact  # noqa: E402

CFG = contact.MailConfig('smtp.example.com', 587, 'bot@example.com', 'pw-secret', 'bot@example.com', 'me@example.com')


class FakeSMTP:
    sent: list = []
    login_ok = True

    def __init__(self, cfg):
        self.cfg = cfg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def login(self, u, p):
        if not FakeSMTP.login_ok:
            raise contact.smtplib.SMTPAuthenticationError(535, b'bad')

    def send_message(self, msg):
        FakeSMTP.sent.append(msg)


@pytest.fixture(autouse=True)
def _reset():
    FakeSMTP.sent = []
    FakeSMTP.login_ok = True
    contact._RECENT.clear()


def test_validation_rules():
    assert contact.validate('Jo Doe', 'jo@example.com', 'Hello there', 'A real message body') == {}
    bad = contact.validate('', 'not-an-email', 'x', 'short')
    assert set(bad) == {'name', 'email', 'subject', 'message'}


def test_header_injection_is_neutralised():
    msg = contact.build_message(CFG, 'Eve\r\nBcc: x@y.com', 'eve@example.com', 'Hi\r\nBcc: z@y.com', 'body text here')
    assert msg['Bcc'] is None and '\n' not in msg['Subject']
    assert msg['To'] == 'me@example.com' and 'eve@example.com' in msg['Reply-To']


def test_send_message_delivers_and_hides_password():
    contact.send_message('Jo Doe', 'jo@example.com', 'Hello there', 'A real message body',
                         cfg=CFG, smtp_factory=FakeSMTP)
    assert len(FakeSMTP.sent) == 1 and 'pw-secret' not in FakeSMTP.sent[0].as_string()


def test_auth_failure_gives_safe_message():
    FakeSMTP.login_ok = False
    with pytest.raises(contact.ContactError) as e:
        contact.send_message('Jo Doe', 'jo@example.com', 'Hello there', 'A real message body',
                             cfg=CFG, smtp_factory=FakeSMTP)
    assert 'pw-secret' not in str(e.value)


def test_config_layouts():
    assert contact.load_config({}) is None
    c = contact.load_config({'email': {'user': 'a@gmail.com', 'password': 'abcd efgh ijkl mnop'}})
    assert c.host == 'smtp.gmail.com' and c.port == 587 and c.password == 'abcdefghijklmnop'
    c = contact.load_config({'SMTP_HOST': 'h.example', 'SMTP_PORT': '465', 'SMTP_USER': 'u@x.io',
                             'SMTP_PASSWORD': 'p', 'CONTACT_TO': 'to@x.io'})
    assert (c.host, c.port, c.to) == ('h.example', 465, 'to@x.io')


def test_rate_limit():
    for _ in range(contact._GLOBAL_LIMIT):
        contact._RECENT.append(contact.time.monotonic())
    with pytest.raises(contact.ContactError):
        contact.check_global_rate()


def test_page_sends_then_clears_all_fields(monkeypatch):
    sent = []
    monkeypatch.setattr(contact, 'load_config', lambda secrets=None: CFG)
    monkeypatch.setattr(contact, 'send_message', lambda *a, **k: sent.append(a))
    at = AppTest.from_file(str(ROOT / 'views' / 'contact.py'), default_timeout=60).run()
    assert not at.exception
    at.text_input(key='contact_name').set_value('Jo Doe')
    at.text_input(key='contact_email').set_value('jo@example.com')
    at.text_input(key='contact_subject').set_value('Hello there')
    at.text_area(key='contact_message').set_value('A real message body')
    next(b for b in at.button if b.label == 'Send message').click()
    at.run()
    assert not at.exception and len(sent) == 1
    assert any('has been sent' in s.value for s in at.success)
    for k in ('contact_name', 'contact_email', 'contact_subject'):
        assert at.text_input(key=k).value == ''
    assert at.text_area(key='contact_message').value == ''


def test_page_keeps_fields_when_invalid(monkeypatch):
    monkeypatch.setattr(contact, 'load_config', lambda secrets=None: CFG)
    at = AppTest.from_file(str(ROOT / 'views' / 'contact.py'), default_timeout=60).run()
    at.text_input(key='contact_name').set_value('Jo Doe')
    at.text_input(key='contact_email').set_value('bad')
    next(b for b in at.button if b.label == 'Send message').click()
    at.run()
    assert at.error and at.text_input(key='contact_name').value == 'Jo Doe'


def test_page_disabled_when_not_configured(monkeypatch):
    monkeypatch.setattr(contact, 'load_config', lambda secrets=None: None)
    at = AppTest.from_file(str(ROOT / 'views' / 'contact.py'), default_timeout=60).run()
    assert not at.exception and at.warning
    assert next(b for b in at.button if b.label == 'Send message').disabled
