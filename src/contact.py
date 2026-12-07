"""Contact-form backend: validation, spam protection and SMTP delivery.

Mail settings are read from Streamlit secrets (or environment variables). Several common layouts work:

    [email]                      # or [smtp] / [mail] / [contact]
    host = "smtp.gmail.com"      # optional for Gmail / Outlook / Yahoo addresses
    port = 587                   # 465 = SSL, anything else = STARTTLS
    user = "you@gmail.com"       # also: username, sender, address
    password = "app-password"    # also: app_password, pass
    to = "you@gmail.com"         # optional; defaults to the developer address
    from_addr = "you@gmail.com"  # optional; defaults to user

or flat top-level keys: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD, SMTP_FROM, CONTACT_TO
(also EMAIL_HOST, EMAIL_PORT, EMAIL_USER / EMAIL_ADDRESS, EMAIL_PASSWORD, EMAIL_TO).
The password is never shown, logged or returned in an error.
"""
from __future__ import annotations

import os
import re
import smtplib
import ssl
import time
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr

from .config import DEVELOPER
from .data.secrets import redact
from .log import get_logger

log = get_logger('contact')

MAX_NAME, MAX_SUBJECT, MAX_MESSAGE = 80, 150, 3000
MIN_MESSAGE = 10
SECTIONS = ('email', 'smtp', 'mail', 'contact')
_FIELDS = {
    'host': ('SMTP_HOST', 'EMAIL_HOST', 'MAIL_HOST', 'host', 'server', 'smtp_server', 'smtp_host'),
    'port': ('SMTP_PORT', 'EMAIL_PORT', 'MAIL_PORT', 'port', 'smtp_port'),
    'user': ('SMTP_USER', 'SMTP_USERNAME', 'EMAIL_USER', 'EMAIL_ADDRESS', 'MAIL_USER', 'user', 'username',
             'sender', 'address', 'email', 'sender_email'),
    'password': ('SMTP_PASSWORD', 'SMTP_PASS', 'EMAIL_PASSWORD', 'EMAIL_PASS', 'MAIL_PASSWORD', 'password',
                 'pass', 'app_password', 'sender_password'),
    'sender': ('SMTP_FROM', 'EMAIL_FROM', 'MAIL_FROM', 'from', 'from_addr', 'from_email'),
    'to': ('CONTACT_TO', 'CONTACT_EMAIL', 'EMAIL_TO', 'MAIL_TO', 'to', 'recipient', 'receiver', 'to_email'),
}
_KNOWN_HOSTS = {'gmail.com': 'smtp.gmail.com', 'googlemail.com': 'smtp.gmail.com',
                'outlook.com': 'smtp-mail.outlook.com', 'hotmail.com': 'smtp-mail.outlook.com',
                'live.com': 'smtp-mail.outlook.com', 'yahoo.com': 'smtp.mail.yahoo.com',
                'zoho.com': 'smtp.zoho.com'}
_EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
                       r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")


@dataclass(frozen=True)
class MailConfig:
    host: str
    port: int
    user: str
    password: str
    sender: str
    to: str


class ContactError(Exception):
    """A user-facing problem (validation, rate limit, or mail not configured/failed)."""


def _lookup(secrets, names: tuple[str, ...]) -> str | None:
    """Flat UPPER_CASE keys at the top level; any spelling inside an [email]/[smtp]/[mail]/[contact] section."""
    def _get(container, keys):
        for n in keys:
            try:
                if n in container:
                    v = container[n]
                    if isinstance(v, (str, int)) and str(v).strip():
                        return str(v).strip()
            except Exception:  # noqa: BLE001
                continue
        return None

    got = _get(secrets, [n for n in names if n.isupper()])
    if got:
        return got
    for sec in SECTIONS:
        try:
            if sec in secrets:
                got = _get(secrets[sec], names)
                if got:
                    return got
        except Exception:  # noqa: BLE001
            continue
    for n in names:
        if n.isupper() and os.environ.get(n):
            return os.environ[n].strip()
    return None


def load_config(secrets=None) -> MailConfig | None:
    """Mail settings, or None when no usable credentials are configured."""
    if secrets is None:
        try:
            import streamlit as st
            secrets = st.secrets
            len(secrets)                 # raises when there is no secrets file
        except Exception:  # noqa: BLE001
            secrets = {}
    g = {k: _lookup(secrets, v) for k, v in _FIELDS.items()}
    if not g['user'] or not g['password']:
        return None
    domain = g['user'].rsplit('@', 1)[-1].lower() if '@' in g['user'] else ''
    host = g['host'] or _KNOWN_HOSTS.get(domain)
    if not host:
        return None
    try:
        port = int(g['port'] or 587)
    except ValueError:
        port = 587
    # Gmail app passwords are often pasted with spaces
    password = re.sub(r'\s+', '', g['password']) if host.endswith('gmail.com') else g['password']
    to = g['to'] or DEVELOPER['email']
    return MailConfig(host=host, port=port, user=g['user'], password=password,
                      sender=g['sender'] or g['user'], to=to)


def clean_line(text: str) -> str:
    """Single-line text: strips control characters/newlines (blocks email header injection)."""
    return re.sub(r'\s+', ' ', re.sub(r'[\x00-\x1f\x7f]', ' ', text or '')).strip()


def validate(name: str, email: str, subject: str, message: str) -> dict[str, str]:
    """Return a dict of field -> error (empty when valid)."""
    errors: dict[str, str] = {}
    n, e, s, m = clean_line(name), clean_line(email), clean_line(subject), (message or '').strip()
    if len(n) < 2:
        errors['name'] = 'Please enter your name.'
    elif len(n) > MAX_NAME:
        errors['name'] = f'Name must be at most {MAX_NAME} characters.'
    if not _EMAIL_RE.match(e) or len(e) > 254:
        errors['email'] = 'Please enter a valid email address.'
    if len(s) < 3:
        errors['subject'] = 'Please enter a subject (at least 3 characters).'
    elif len(s) > MAX_SUBJECT:
        errors['subject'] = f'Subject must be at most {MAX_SUBJECT} characters.'
    if len(m) < MIN_MESSAGE:
        errors['message'] = f'Please write a message (at least {MIN_MESSAGE} characters).'
    elif len(m) > MAX_MESSAGE:
        errors['message'] = f'Message must be at most {MAX_MESSAGE} characters.'
    return errors


_RECENT: list[float] = []       # process-wide send times (spam / quota protection)
_GLOBAL_LIMIT, _WINDOW_S = 20, 3600
SESSION_COOLDOWN_S = 30


def check_global_rate(now: float | None = None) -> None:
    now = time.monotonic() if now is None else now
    _RECENT[:] = [t for t in _RECENT if now - t < _WINDOW_S]
    if len(_RECENT) >= _GLOBAL_LIMIT:
        raise ContactError('Too many messages were sent recently. Please try again later or email directly.')


def build_message(cfg: MailConfig, name: str, email: str, subject: str, message: str) -> EmailMessage:
    n, e, s = clean_line(name), clean_line(email), clean_line(subject)
    msg = EmailMessage()
    msg['Subject'] = f'[Eigenfolio] {s}'
    msg['From'] = formataddr(('Eigenfolio contact form', cfg.sender))
    msg['To'] = cfg.to
    msg['Reply-To'] = formataddr((n, e))
    msg.set_content(f'New message from the Eigenfolio contact form\n\nName: {n}\nEmail: {e}\n'
                    f'Subject: {s}\n\n{message.strip()}\n')
    return msg


def send_message(name: str, email: str, subject: str, message: str,
                 cfg: MailConfig | None = None, smtp_factory=None) -> None:
    """Validate and send. Raises :class:`ContactError` with a safe message on any problem."""
    errors = validate(name, email, subject, message)
    if errors:
        raise ContactError(' '.join(errors.values()))
    cfg = cfg or load_config()
    if cfg is None:
        raise ContactError('The contact form is not configured on this server '
                           '(email settings are missing in the app secrets).')
    check_global_rate()
    msg = build_message(cfg, name, email, subject, message)
    try:
        ctx = ssl.create_default_context()
        if smtp_factory is not None:
            server = smtp_factory(cfg)
        elif cfg.port == 465:
            server = smtplib.SMTP_SSL(cfg.host, cfg.port, timeout=20, context=ctx)
        else:
            server = smtplib.SMTP(cfg.host, cfg.port, timeout=20)
            server.starttls(context=ctx)
        with server:
            server.login(cfg.user, cfg.password)
            server.send_message(msg)
    except smtplib.SMTPAuthenticationError:
        log.error('SMTP authentication failed for %s', cfg.user)
        raise ContactError('The mail server rejected the login. The site owner needs to check '
                           'the email credentials (Gmail needs an app password).') from None
    except (smtplib.SMTPException, OSError) as exc:
        log.error('SMTP send failed: %s', redact(f'{type(exc).__name__}: {exc}', cfg.password))
        raise ContactError('The message could not be sent right now. Please try again in a few minutes.') from None
    _RECENT.append(time.monotonic())
    log.info('Contact message sent (%d chars)', len(message))
