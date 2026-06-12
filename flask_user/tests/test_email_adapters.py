"""Tests for Reply-To and custom email header support across the EmailAdapters
and the EmailManager calling convention.
"""

import pytest

from flask_user import ConfigError
from flask_user.email_adapters import (
    SMTPEmailAdapter, SendmailEmailAdapter, SendgridEmailAdapter)


# Settings defaults
# -----------------

def test_email_settings_defaults(app):
    """Unset reply-to/headers settings keep their (falsy) defaults => original behavior."""
    um = app.user_manager
    assert um.USER_EMAIL_REPLY_TO_EMAIL == ''
    assert um.USER_EMAIL_REPLY_TO_NAME == ''
    assert um.USER_EMAIL_HEADERS is None


# SMTPEmailAdapter
# ----------------

def test_smtp_adapter_reply_to_and_headers(app):
    adapter = SMTPEmailAdapter(app)
    message = adapter._create_message(
        'to@example.com', 'Subject', '<b>html</b>', 'text',
        'sender@example.com', 'Sender',
        reply_to_email='reply@example.com', reply_to_name='Reply',
        headers={'X-Test': '1'})
    assert message.reply_to == '"Reply" <reply@example.com>'
    assert message.extra_headers == {'X-Test': '1'}


def test_smtp_adapter_reply_to_without_name(app):
    adapter = SMTPEmailAdapter(app)
    message = adapter._create_message(
        'to@example.com', 'Subject', '<b>html</b>', 'text',
        'sender@example.com', 'Sender',
        reply_to_email='reply@example.com', reply_to_name='', headers=None)
    assert message.reply_to == 'reply@example.com'


def test_smtp_adapter_without_reply_to_or_headers(app):
    """When unconfigured the built message is identical to the original behavior."""
    adapter = SMTPEmailAdapter(app)
    message = adapter._create_message(
        'to@example.com', 'Subject', '<b>html</b>', 'text',
        'sender@example.com', 'Sender',
        reply_to_email=None, reply_to_name=None, headers=None)
    assert message.reply_to is None
    assert message.extra_headers is None


# SendmailEmailAdapter
# --------------------

def test_sendmail_adapter_reply_to(app):
    adapter = SendmailEmailAdapter(app)
    message = adapter._create_message(
        'to@example.com', 'Subject', '<b>html</b>', 'text',
        'sender@example.com', 'Sender',
        reply_to_email='reply@example.com', reply_to_name='Reply', headers=None)
    assert message.reply_to == '"Reply" <reply@example.com>'


def test_sendmail_adapter_headers_raise_config_error(app):
    """Flask-Sendmail can't set custom headers, so configuring them must fail loudly."""
    adapter = SendmailEmailAdapter(app)
    with pytest.raises(ConfigError):
        adapter._create_message(
            'to@example.com', 'Subject', '<b>html</b>', 'text',
            'sender@example.com', 'Sender',
            reply_to_email=None, reply_to_name=None, headers={'X-Test': '1'})


# SendgridEmailAdapter
# --------------------

def test_sendgrid_adapter_reply_to_and_headers(app):
    adapter = SendgridEmailAdapter(app)
    mail = adapter._create_message(
        'to@example.com', 'Subject', '<b>html</b>', 'text',
        'sender@example.com', 'Sender',
        reply_to_email='reply@example.com', reply_to_name='Reply',
        headers={'X-Test': '1'})
    body = mail.get()
    assert body['reply_to'] == {'name': 'Reply', 'email': 'reply@example.com'}
    assert body['headers'] == {'X-Test': '1'}


def test_sendgrid_adapter_without_reply_to_or_headers(app):
    adapter = SendgridEmailAdapter(app)
    mail = adapter._create_message(
        'to@example.com', 'Subject', '<b>html</b>', 'text',
        'sender@example.com', 'Sender',
        reply_to_email=None, reply_to_name=None, headers=None)
    body = mail.get()
    assert not body.get('reply_to')
    assert not body.get('headers')


# EmailManager calling convention
# -------------------------------

class _RecordingAdapter(object):
    """Fake EmailAdapter that records how send_email_message is called."""
    def __init__(self):
        self.calls = []

    def send_email_message(self, recipient, subject, html_message, text_message,
                           sender_email, sender_name, **kwargs):
        self.calls.append(dict(
            recipient=recipient, sender_email=sender_email,
            sender_name=sender_name, kwargs=kwargs))


def test_email_manager_forwards_reply_to_and_headers(app):
    user_manager = app.user_manager
    email_manager = user_manager.email_manager
    recorder = _RecordingAdapter()

    # Save state so other tests are unaffected
    orig_adapter = user_manager.email_adapter
    orig_reply_to_email = email_manager.reply_to_email
    orig_reply_to_name = email_manager.reply_to_name
    orig_headers = email_manager.headers
    try:
        user_manager.email_adapter = recorder
        user = user_manager.db_manager.UserClass(email='recipient@example.com')
        template = user_manager.USER_PASSWORD_CHANGED_EMAIL_TEMPLATE

        # Configured: the optional arguments are forwarded as keyword arguments
        email_manager.reply_to_email = 'reply@example.com'
        email_manager.reply_to_name = 'Reply'
        email_manager.headers = {'X-Test': '1'}
        email_manager._render_and_send_email('recipient@example.com', user, template)
        assert len(recorder.calls) == 1
        assert recorder.calls[0]['kwargs'] == dict(
            reply_to_email='reply@example.com',
            reply_to_name='Reply',
            headers={'X-Test': '1'})

        # Unconfigured: called with the original 6-argument signature (no extra kwargs)
        recorder.calls = []
        email_manager.reply_to_email = ''
        email_manager.reply_to_name = ''
        email_manager.headers = None
        email_manager._render_and_send_email('recipient@example.com', user, template)
        assert len(recorder.calls) == 1
        assert recorder.calls[0]['kwargs'] == {}
    finally:
        user_manager.email_adapter = orig_adapter
        email_manager.reply_to_email = orig_reply_to_email
        email_manager.reply_to_name = orig_reply_to_name
        email_manager.headers = orig_headers
