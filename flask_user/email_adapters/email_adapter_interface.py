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
                           reply_to=None, headers=None):
        """ Send email message via an email mailer.

        Args:
            recipient: Email address or tuple of (Name, Email-address).
            subject: Subject line.
            html_message: The message body in HTML.
            text_message: The message body in plain text.
            sender_email: Sender's email address.
            sender_name: Sender's display name.
            reply_to (str, optional): Reply-to email address. Defaults to None (no reply-to header).
            headers (dict, optional): Dictionary of custom headers to include in the email.
                Keys are header names, values are header values. Defaults to None (no extra headers).
        """
        raise NotImplementedError
