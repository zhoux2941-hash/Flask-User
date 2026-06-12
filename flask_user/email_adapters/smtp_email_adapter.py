"""This module implements the EmailAdapter interface for SMTP.
"""

# Author: Ling Thio <ling.thio@gmail.com>
# Copyright (c) 2013 Ling Thio

from __future__ import print_function
import smtplib
import socket

from flask import current_app

# Non-system imports are moved into the methods to make them an optional requirement

from flask_user import ConfigError, EmailError
from flask_user.email_adapters import EmailAdapterInterface


class SMTPEmailAdapter(EmailAdapterInterface):
    """ Implements the EmailAdapter interface to send emails with SMTP using Flask-Mail."""
    def __init__(self, app):
        """Check config settings and setup Flask-Mail.

        Args:
            app(Flask): The Flask application instance.
        """

        super(SMTPEmailAdapter, self).__init__(app)

        # Setup Flask-Mail
        try:
            from flask_mail import Mail
        except ImportError:
            raise ConfigError(
                "The Flask-Mail package is missing. Install Flask-Mail with 'pip install Flask-Mail'.")
        self.mail = Mail(app)

    def _create_message(self, recipient, subject, html_message, text_message,
                        sender_email, sender_name, reply_to_email, reply_to_name, headers):
        """ Build a Flask-Mail Message, including optional Reply-To and extra headers. """
        from flask_mail import Message

        # Construct sender from sender_name and sender_email
        sender = '"%s" <%s>' % (sender_name, sender_email) if sender_name else sender_email

        # Construct optional Reply-To from reply_to_name and reply_to_email
        reply_to = None
        if reply_to_email:
            reply_to = '"%s" <%s>' % (reply_to_name, reply_to_email) if reply_to_name else reply_to_email

        return Message(
            subject,
            sender=sender,
            recipients=[recipient],
            html=html_message,
            body=text_message,
            reply_to=reply_to,
            extra_headers=headers)

    def send_email_message(self, recipient, subject, html_message, text_message,
                           sender_email, sender_name,
                           reply_to_email=None, reply_to_name=None, headers=None):
        """ Send email message via Flask-Mail.

        Args:
            recipient: Email address or tuple of (Name, Email-address).
            subject: Subject line.
            html_message: The message body in HTML.
            text_message: The message body in plain text.
            sender_email: The sender's email address.
            sender_name: The sender's name.
            reply_to_email: Optional Reply-To email address.
            reply_to_name: Optional Reply-To name (combined with reply_to_email).
            headers: Optional dict of extra email headers.
        """

        # Prepare email message (built unconditionally so it can be inspected and tested)
        message = self._create_message(
            recipient, subject, html_message, text_message,
            sender_email, sender_name, reply_to_email, reply_to_name, headers)

        # Send email via SMTP except when we're testing
        if not current_app.testing:  # pragma: no cover
            try:
                # Send email message
                self.mail.send(message)

            # Print helpful error messages on exceptions
            except (socket.gaierror, socket.error) as e:
                raise EmailError('SMTP Connection error: Check your MAIL_SERVER and MAIL_PORT settings.')
            except smtplib.SMTPAuthenticationError:
                raise EmailError('SMTP Authentication error: Check your MAIL_USERNAME and MAIL_PASSWORD settings.')

