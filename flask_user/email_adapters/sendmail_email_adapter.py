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

    def send_email_message(self, recipient, subject, html_message, text_message,
                           sender_email, sender_name,
                           reply_to=None, headers=None):
        """ Send email message via Flask-Sendmail.

        Args:
            recipient: Email address or tuple of (Name, Email-address).
            subject: Subject line.
            html_message: The message body in HTML.
            text_message: The message body in plain text.
            sender_email: Sender's email address.
            sender_name: Sender's display name.
            reply_to (str, optional): Reply-to email address. Defaults to None.
            headers (dict, optional): Custom headers dict. Defaults to None.
        """

        # Construct sender from sender_name and sender_email
        sender = '"%s" <%s>' % (sender_name, sender_email) if sender_name else sender_email

        if not current_app.testing:  # pragma: no cover

            # Prepare email message
            from flask_sendmail import Message

            # Build optional kwargs to preserve backward compatibility
            message_kwargs = dict(
                subject=subject,
                sender=sender,
                recipients=[recipient],
                html=html_message,
                body=text_message,
            )
            if reply_to:
                message_kwargs['reply_to'] = reply_to
            if headers:
                message_kwargs['extra_headers'] = headers

            message = Message(**message_kwargs)

            # Send email message
            self.mail.send(message)


