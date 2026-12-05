"""Contact-form validation and SMTP delivery through Gmail."""
from __future__ import annotations

import os
import re
import smtplib
import ssl
from collections.abc import Mapping
from email.message import EmailMessage
from typing import Any

from .config import DEVELOPER

_EMAIL_RE = re.compile(r"^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$")


def _lookup(source: Mapping[str, Any], names: tuple[str, ...]) -> str | None:
    for name in names:
        value = source.get(name)
        if value is not None and str(value).strip():
            return str(value).strip()
    return None


def mail_settings(secrets: Mapping[str, Any] | None = None,
                  environ: Mapping[str, str] | None = None) -> dict[str, str | None]:
    """Read Gmail credentials from Streamlit secrets or environment variables.

    Streamlit secrets may be flat (``GMAIL_EMAIL`` / ``GMAIL_APP_PASSWORD``) or
    grouped under ``[gmail]`` / ``[email]`` (``sender`` and ``app_password``).
    Environment variables are also supported for local deployment.
    """
    secrets = secrets or {}
    environ = environ or os.environ
    groups = [secrets]
    for group_name in ('gmail', 'email', 'smtp'):
        group = secrets.get(group_name)
        if isinstance(group, Mapping):
            groups.append(group)

    def setting(names: tuple[str, ...]) -> str | None:
        for group in groups:
            value = _lookup(group, names)
            if value:
                return value
        return _lookup(environ, names)

    return {
        'sender': setting(('GMAIL_EMAIL', 'SMTP_EMAIL', 'EMAIL_ADDRESS', 'sender', 'email', 'username')),
        'password': setting(('GMAIL_APP_PASSWORD', 'GMAIL_SECURITY_KEY', 'SMTP_PASSWORD',
                             'EMAIL_APP_PASSWORD', 'EMAIL_PASSWORD', 'app_password', 'password')),
        'recipient': setting(('CONTACT_RECIPIENT', 'recipient')) or DEVELOPER['email'],
    }


def validate_contact(name: str, email: str, subject: str, message: str) -> tuple[str, str, str, str]:
    """Normalize and validate user-supplied contact fields before mailing."""
    name, email = name.strip(), email.strip()
    subject, message = subject.strip(), message.strip()
    if not name or len(name) > 120 or any(ch in name for ch in '\r\n'):
        raise ValueError('Enter your name (up to 120 characters).')
    if not _EMAIL_RE.fullmatch(email) or len(email) > 254:
        raise ValueError('Enter a valid email address.')
    if not subject or len(subject) > 180 or any(ch in subject for ch in '\r\n'):
        raise ValueError('Enter a subject (up to 180 characters).')
    if not message or len(message) > 10000:
        raise ValueError('Enter a message (up to 10,000 characters).')
    return name, email, subject, message


def send_contact_email(name: str, email: str, subject: str, message: str,
                       sender: str, app_password: str, recipient: str) -> None:
    """Send one contact message over Gmail SMTP SSL; credentials are never logged."""
    name, email, subject, message = validate_contact(name, email, subject, message)
    sender, app_password, recipient = sender.strip(), app_password.strip(), recipient.strip()
    if not _EMAIL_RE.fullmatch(sender) or not _EMAIL_RE.fullmatch(recipient) or not app_password:
        raise ValueError('Email delivery is not configured.')

    mail = EmailMessage()
    mail['Subject'] = f'Eigenfolio contact: {subject}'
    mail['From'] = sender
    mail['To'] = recipient
    mail['Reply-To'] = email
    mail.set_content(f'Name: {name}\nEmail: {email}\nSubject: {subject}\n\n{message}')

    context = ssl.create_default_context()
    with smtplib.SMTP_SSL('smtp.gmail.com', 465, context=context, timeout=20) as smtp:
        smtp.login(sender, app_password)
        smtp.send_message(mail)
