"""Tests for contact-form validation, configuration, and SMTP delivery."""
from email.message import EmailMessage

import pytest

from src.contact import mail_settings, send_contact_email, validate_contact


def test_validate_contact_trims_and_accepts_valid_fields():
    assert validate_contact(' Ajeet ', ' person@example.com ', ' Hello ', ' Message ') == (
        'Ajeet', 'person@example.com', 'Hello', 'Message')


@pytest.mark.parametrize('fields', [
    ('', 'person@example.com', 'Hi', 'Message'),
    ('Name', 'bad-address', 'Hi', 'Message'),
    ('Name', 'person@example.com', 'bad\nsubject', 'Message'),
    ('Name', 'person@example.com', 'Hi', '   '),
])
def test_validate_contact_rejects_invalid_fields(fields):
    with pytest.raises(ValueError):
        validate_contact(*fields)


def test_mail_settings_supports_flat_and_grouped_streamlit_secrets():
    assert mail_settings(
        {'gmail': {'sender': 'sender@gmail.com', 'app_password': 'secret'}}, {}) == {
            'sender': 'sender@gmail.com', 'password': 'secret', 'recipient': 'ajeetk095@gmail.com'}
    assert mail_settings({}, {'GMAIL_EMAIL': 'sender@gmail.com',
                              'GMAIL_APP_PASSWORD': 'secret'})['password'] == 'secret'


def test_send_contact_email_uses_ssl_and_reply_to(monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, context, timeout):
            assert (host, port, timeout) == ('smtp.gmail.com', 465, 20)
            assert context is not None

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def login(self, username, password):
            assert (username, password) == ('sender@gmail.com', 'app-password')

        def send_message(self, message: EmailMessage):
            sent.append(message)

    monkeypatch.setattr('src.contact.smtplib.SMTP_SSL', FakeSMTP)
    send_contact_email('Sender Name', 'person@example.com', 'Project', 'Hello',
                       'sender@gmail.com', 'app-password', 'ajeetk095@gmail.com')
    assert sent[0]['To'] == 'ajeetk095@gmail.com'
    assert sent[0]['Reply-To'] == 'person@example.com'
    assert 'Sender Name' in sent[0].get_content()
    assert 'Hello' in sent[0].get_content()
