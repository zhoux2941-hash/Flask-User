"""This module defines the EmailAdapter interface.
"""

# Author: Ling Thio <ling.thio@gmail.com>
# Copyright (c) 2013 Ling Thio

from __future__ import print_function

from flask_user import ConfigError


class EmailAdapterInterface(object):
    """ Define the EmailAdapter interface to send emails through various email services."""

    def __init__(self, app):
        """
        Args:
            app(Flask): The Flask application instance.
        """
        pass

    def send_email_message(self, recipient, subject, html_message, text_message,
                           sender_email, sender_name,
                           reply_to_email=None, reply_to_name=None, headers=None):
        """ Send email message via an email mailer.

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
        raise NotImplementedError
