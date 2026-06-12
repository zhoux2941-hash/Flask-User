"""Tests for EmailAdapter reply-to and custom headers support.

Tests cover:
- Each adapter (SMTP, Sendmail, SendGrid) correctly passes reply_to and headers
  to the underlying mail library.
- EmailManager correctly reads config and forwards reply_to/headers to the adapter.
- Backward compatibility: when reply_to/headers are not configured, behavior is unchanged.
"""

import pytest
from unittest.mock import MagicMock, patch, call

from flask import Flask


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_app(**extra_config):
    """Create a minimal Flask app with required email config."""
    app = Flask(__name__)
    app.config['TESTING'] = False  # allow adapter send paths to execute
    app.config['MAIL_SUPPRESS_SEND'] = True
    app.config['MAIL_SERVER'] = 'localhost'
    app.config['MAIL_PORT'] = 25
    app.config.update(extra_config)
    return app


# ===========================================================================
# SMTPEmailAdapter tests
# ===========================================================================

class TestSMTPEmailAdapter:

    @patch('flask_mail.Mail')
    def test_send_without_reply_to_and_headers(self, MockMail):
        """No reply_to/headers → Message constructed without those kwargs."""
        from flask_user.email_adapters.smtp_email_adapter import SMTPEmailAdapter

        app = _make_app()
        adapter = SMTPEmailAdapter(app)

        with app.app_context():
            with patch('flask_mail.Message') as MockMsg:
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender')

                kwargs = MockMsg.call_args
                # reply_to and extra_headers should NOT be in kwargs
                assert 'reply_to' not in kwargs.kwargs
                assert 'extra_headers' not in kwargs.kwargs

    @patch('flask_mail.Mail')
    def test_send_with_reply_to(self, MockMail):
        """reply_to is passed through to Message."""
        from flask_user.email_adapters.smtp_email_adapter import SMTPEmailAdapter

        app = _make_app()
        adapter = SMTPEmailAdapter(app)

        with app.app_context():
            with patch('flask_mail.Message') as MockMsg:
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    reply_to='reply@example.com')

                assert MockMsg.call_args.kwargs['reply_to'] == 'reply@example.com'

    @patch('flask_mail.Mail')
    def test_send_with_headers(self, MockMail):
        """headers dict is passed as extra_headers to Message."""
        from flask_user.email_adapters.smtp_email_adapter import SMTPEmailAdapter

        app = _make_app()
        adapter = SMTPEmailAdapter(app)

        with app.app_context():
            with patch('flask_mail.Message') as MockMsg:
                custom_headers = {'X-Campaign': 'welcome', 'X-Source': 'app'}
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    headers=custom_headers)

                assert MockMsg.call_args.kwargs['extra_headers'] == custom_headers

    @patch('flask_mail.Mail')
    def test_send_with_reply_to_and_headers(self, MockMail):
        """Both reply_to and headers are passed through simultaneously."""
        from flask_user.email_adapters.smtp_email_adapter import SMTPEmailAdapter

        app = _make_app()
        adapter = SMTPEmailAdapter(app)

        with app.app_context():
            with patch('flask_mail.Message') as MockMsg:
                custom_headers = {'X-Campaign': 'test'}
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    reply_to='reply@example.com',
                    headers=custom_headers)

                kw = MockMsg.call_args.kwargs
                assert kw['reply_to'] == 'reply@example.com'
                assert kw['extra_headers'] == custom_headers


# ===========================================================================
# SendmailEmailAdapter tests
# ===========================================================================

class TestSendmailEmailAdapter:

    @patch('flask_sendmail.Mail')
    def test_send_without_reply_to_and_headers(self, MockMail):
        """No reply_to/headers → Message constructed without those kwargs."""
        from flask_user.email_adapters.sendmail_email_adapter import SendmailEmailAdapter

        app = _make_app()
        adapter = SendmailEmailAdapter(app)

        with app.app_context():
            with patch('flask_sendmail.Message') as MockMsg:
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender')

                kwargs = MockMsg.call_args
                assert 'reply_to' not in kwargs.kwargs
                assert 'extra_headers' not in kwargs.kwargs
                # Verify sender is now passed (bug fix)
                assert 'sender' in kwargs.kwargs

    @patch('flask_sendmail.Mail')
    def test_send_with_reply_to(self, MockMail):
        """reply_to is passed through to Message."""
        from flask_user.email_adapters.sendmail_email_adapter import SendmailEmailAdapter

        app = _make_app()
        adapter = SendmailEmailAdapter(app)

        with app.app_context():
            with patch('flask_sendmail.Message') as MockMsg:
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    reply_to='reply@example.com')

                assert MockMsg.call_args.kwargs['reply_to'] == 'reply@example.com'

    @patch('flask_sendmail.Mail')
    def test_send_with_headers(self, MockMail):
        """headers dict is passed as extra_headers to Message."""
        from flask_user.email_adapters.sendmail_email_adapter import SendmailEmailAdapter

        app = _make_app()
        adapter = SendmailEmailAdapter(app)

        with app.app_context():
            with patch('flask_sendmail.Message') as MockMsg:
                custom_headers = {'X-Campaign': 'welcome'}
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    headers=custom_headers)

                assert MockMsg.call_args.kwargs['extra_headers'] == custom_headers

    @patch('flask_sendmail.Mail')
    def test_send_with_reply_to_and_headers(self, MockMail):
        """Both reply_to and headers are passed through simultaneously."""
        from flask_user.email_adapters.sendmail_email_adapter import SendmailEmailAdapter

        app = _make_app()
        adapter = SendmailEmailAdapter(app)

        with app.app_context():
            with patch('flask_sendmail.Message') as MockMsg:
                custom_headers = {'X-Campaign': 'test'}
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    reply_to='reply@example.com',
                    headers=custom_headers)

                kw = MockMsg.call_args.kwargs
                assert kw['reply_to'] == 'reply@example.com'
                assert kw['extra_headers'] == custom_headers


# ===========================================================================
# SendgridEmailAdapter tests
# ===========================================================================

class TestSendgridEmailAdapter:

    def _make_adapter(self, app):
        """Patch sendgrid imports and create adapter."""
        from flask_user.email_adapters.sendgrid_email_adapter import SendgridEmailAdapter
        adapter = SendgridEmailAdapter(app)
        return adapter

    @patch('sendgrid.SendGridAPIClient')
    def test_send_without_reply_to_and_headers(self, MockSG):
        """No reply_to/headers → mail.reply_to not set, no headers in body."""
        app = _make_app(SENDGRID_API_KEY='test-key')
        adapter = self._make_adapter(app)

        with app.app_context():
            with patch('sendgrid.helpers.mail.Mail') as MockMail, \
                 patch('sendgrid.helpers.mail.Email') as MockEmail, \
                 patch('sendgrid.helpers.mail.Content'):

                mock_mail_instance = MagicMock()
                mock_mail_instance.get.return_value = {'personalizations': []}
                MockMail.return_value = mock_mail_instance

                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender')

                # reply_to should NOT be assigned on the mail instance
                # (MagicMock auto-creates attributes, so we check it was not explicitly set)
                # The key check: Email was NOT called with a reply_to address
                email_calls = MockEmail.call_args_list
                # Email is called for from_email and to_email only (2 times), not for reply_to
                assert len(email_calls) == 2

    @patch('sendgrid.SendGridAPIClient')
    def test_send_with_reply_to(self, MockSG):
        """reply_to is set on the mail object as an Email instance."""
        app = _make_app(SENDGRID_API_KEY='test-key')
        adapter = self._make_adapter(app)

        with app.app_context():
            with patch('sendgrid.helpers.mail.Mail') as MockMail, \
                 patch('sendgrid.helpers.mail.Email') as MockEmail, \
                 patch('sendgrid.helpers.mail.Content'):

                mock_mail_instance = MagicMock()
                mock_mail_instance.get.return_value = {'personalizations': []}
                MockMail.return_value = mock_mail_instance

                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    reply_to='reply@example.com')

                # Email should be called 3 times: from, to, reply_to
                email_calls = MockEmail.call_args_list
                assert len(email_calls) == 3
                MockEmail.assert_any_call('reply@example.com')

    @patch('sendgrid.SendGridAPIClient')
    def test_send_with_headers(self, MockSG):
        """headers dict is added to the request_body."""
        app = _make_app(SENDGRID_API_KEY='test-key')
        adapter = self._make_adapter(app)

        with app.app_context():
            with patch('sendgrid.helpers.mail.Mail') as MockMail, \
                 patch('sendgrid.helpers.mail.Email'), \
                 patch('sendgrid.helpers.mail.Content'):

                mock_mail_instance = MagicMock()
                mock_request_body = {'personalizations': []}
                mock_mail_instance.get.return_value = mock_request_body
                MockMail.return_value = mock_mail_instance

                # Mock the sg client chain
                mock_response = MagicMock()
                adapter.sg.client.mail.send.post.return_value = mock_response

                custom_headers = {'X-Campaign': 'welcome', 'X-Source': 'app'}
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    headers=custom_headers)

                # Verify headers were added to request body
                post_call = adapter.sg.client.mail.send.post.call_args
                sent_body = post_call.kwargs['request_body']
                assert sent_body['headers'] == custom_headers

    @patch('sendgrid.SendGridAPIClient')
    def test_send_with_reply_to_and_headers(self, MockSG):
        """Both reply_to and headers are applied simultaneously."""
        app = _make_app(SENDGRID_API_KEY='test-key')
        adapter = self._make_adapter(app)

        with app.app_context():
            with patch('sendgrid.helpers.mail.Mail') as MockMail, \
                 patch('sendgrid.helpers.mail.Email') as MockEmail, \
                 patch('sendgrid.helpers.mail.Content'):

                mock_mail_instance = MagicMock()
                mock_request_body = {'personalizations': []}
                mock_mail_instance.get.return_value = mock_request_body
                MockMail.return_value = mock_mail_instance

                mock_response = MagicMock()
                adapter.sg.client.mail.send.post.return_value = mock_response

                custom_headers = {'X-Campaign': 'test'}
                adapter.send_email_message(
                    'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                    'from@example.com', 'Sender',
                    reply_to='reply@example.com',
                    headers=custom_headers)

                # reply_to: Email called 3 times
                assert len(MockEmail.call_args_list) == 3
                # headers in request body
                post_call = adapter.sg.client.mail.send.post.call_args
                sent_body = post_call.kwargs['request_body']
                assert sent_body['headers'] == custom_headers


# ===========================================================================
# EmailManager forwarding tests
# ===========================================================================

class TestEmailManagerForwarding:

    def _setup_email_manager(self, app, reply_to='', headers=None):
        """Wire up a minimal UserManager + EmailManager with mock adapter."""
        if headers is None:
            headers = {}

        app.config['USER_EMAIL_SENDER_EMAIL'] = 'sender@example.com'
        app.config['USER_EMAIL_SENDER_NAME'] = 'Test Sender'
        app.config['USER_EMAIL_REPLY_TO'] = reply_to
        app.config['USER_EMAIL_HEADERS'] = headers
        app.config['USER_ENABLE_EMAIL'] = True

        # Create a minimal user_manager mock
        mock_um = MagicMock()
        mock_um.USER_APP_NAME = 'TestApp'
        mock_um.USER_EMAIL_SENDER_EMAIL = 'sender@example.com'
        mock_um.USER_EMAIL_SENDER_NAME = 'Test Sender'
        mock_um.USER_EMAIL_REPLY_TO = reply_to
        mock_um.USER_EMAIL_HEADERS = headers
        mock_um.USER_ENABLE_EMAIL = True

        mock_adapter = MagicMock()
        mock_um.email_adapter = mock_adapter

        app.user_manager = mock_um

        from flask_user.email_manager import EmailManager
        em = EmailManager(app)
        return em, mock_adapter

    def test_forward_no_reply_to_no_headers(self):
        """When not configured, reply_to and headers are forwarded as None."""
        app = _make_app()
        with app.app_context():
            em, mock_adapter = self._setup_email_manager(app)
            em._render_and_send_email = MagicMock()
            # Directly call the adapter to verify defaults
            assert em.reply_to is None
            assert em.headers is None

    def test_forward_with_reply_to(self):
        """reply_to config is read and stored on EmailManager."""
        app = _make_app()
        with app.app_context():
            em, mock_adapter = self._setup_email_manager(
                app, reply_to='support@example.com')
            assert em.reply_to == 'support@example.com'

    def test_forward_with_headers(self):
        """headers config is read and stored on EmailManager."""
        app = _make_app()
        custom_headers = {'X-Campaign': 'welcome'}
        with app.app_context():
            em, mock_adapter = self._setup_email_manager(
                app, headers=custom_headers)
            assert em.headers == custom_headers

    def test_render_and_send_email_forwards_params(self):
        """_render_and_send_email passes reply_to and headers to adapter."""
        app = _make_app()
        with app.app_context():
            with patch('flask_user.email_manager.render_template', return_value='test'):
                em, mock_adapter = self._setup_email_manager(
                    app,
                    reply_to='support@example.com',
                    headers={'X-Campaign': 'test'})

                mock_user = MagicMock()
                em._render_and_send_email(
                    'user@example.com', mock_user, 'flask_user/emails/confirm_email')

                # Verify the adapter was called with reply_to and headers
                call_kwargs = mock_adapter.send_email_message.call_args.kwargs
                assert call_kwargs['reply_to'] == 'support@example.com'
                assert call_kwargs['headers'] == {'X-Campaign': 'test'}

    def test_render_and_send_email_forwards_none_when_unconfigured(self):
        """_render_and_send_email passes None when not configured (backward compat)."""
        app = _make_app()
        with app.app_context():
            with patch('flask_user.email_manager.render_template', return_value='test'):
                em, mock_adapter = self._setup_email_manager(app)

                mock_user = MagicMock()
                em._render_and_send_email(
                    'user@example.com', mock_user, 'flask_user/emails/confirm_email')

                call_kwargs = mock_adapter.send_email_message.call_args.kwargs
                assert call_kwargs['reply_to'] is None
                assert call_kwargs['headers'] is None


# ===========================================================================
# Interface contract test
# ===========================================================================

class TestEmailAdapterInterface:

    def test_interface_accepts_new_params(self):
        """EmailAdapterInterface.send_email_message accepts reply_to and headers."""
        from flask_user.email_adapters.email_adapter_interface import EmailAdapterInterface
        iface = EmailAdapterInterface(None)

        # Should not raise TypeError
        with pytest.raises(NotImplementedError):
            iface.send_email_message(
                'to@example.com', 'Subject', '<p>hi</p>', 'hi',
                'from@example.com', 'Sender',
                reply_to='reply@example.com',
                headers={'X-Test': '1'})
