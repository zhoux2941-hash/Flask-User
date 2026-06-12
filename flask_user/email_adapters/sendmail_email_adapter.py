"""This module implements the EmailAdapter interface for sendmail.
"""

# Author: Ling Thio <ling.thio@gmail.com>
# Copyright (c) 2013 Ling Thio

from __future__ import print_function

# Non-system imports are moved into the methods to make them an optional requirement

from flask_user import current_app, ConfigError
from flask_user.email_adapters import EmailAdapterInterface


class SendmailEmailAdapter(EmailAdapterInterface):
    """ Implements the EmailAdapter interface to send emails with sendmail using Flask-Sendmail."""
    def __init__(self, app, sender_email=None, sender_name=None):
        """Check config settings and setup Flask-Sendemail.

        Args:
            app(Flask): The Flask application instance.
        """

        super(SendmailEmailAdapter, self).__init__(app)

        # Setup Flask-Mail
        try:
            from flask_sendmail import Mail
        except ImportError:
            raise ConfigError(
                "The Flask-Sendmail package is missing. Install Flask-Sendmail with 'pip install Flask-Sendmail'.")
        self.mail = Mail(app)

    def _create_message(self, recipient, subject, html_message, text_message,
                        sender_email, sender_name, reply_to_email, reply_to_name, headers):
        """ Build a Flask-Sendmail Message, including an optional Reply-To.

        Flask-Sendmail does not support custom email headers, so a ConfigError
        is raised when the ``headers`` argument is provided.
        """
        if headers:
            raise ConfigError(
                'The SendmailEmailAdapter does not support custom email headers (USER_EMAIL_HEADERS).')

        from flask_sendmail import Message

        # Construct optional Reply-To from reply_to_name and reply_to_email
        reply_to = None
        if reply_to_email:
            reply_to = '"%s" <%s>' % (reply_to_name, reply_to_email) if reply_to_name else reply_to_email

        return Message(
            subject,
            recipients=[recipient],
            html=html_message,
            body=text_message,
            reply_to=reply_to)

    def send_email_message(self, recipient, subject, html_message, text_message,
                           sender_email, sender_name,
                           reply_to_email=None, reply_to_name=None, headers=None):
        """ Send email message via Flask-Sendmail.

        Args:
            recipient: Email address or tuple of (Name, Email-address).
            subject: Subject line.
            html_message: The message body in HTML.
            text_message: The message body in plain text.
            sender_email: The sender's email address.
            sender_name: The sender's name.
            reply_to_email: Optional Reply-To email address.
            reply_to_name: Optional Reply-To name (combined with reply_to_email).
            headers: Not supported by Flask-Sendmail; raises ConfigError if set.
        """

        # Prepare email message (built unconditionally so it can be inspected and tested)
        message = self._create_message(
            recipient, subject, html_message, text_message,
            sender_email, sender_name, reply_to_email, reply_to_name, headers)

        # Send email message except when we're testing
        if not current_app.testing:  # pragma: no cover
            self.mail.send(message)


