.. _EmailAdapterInterface:

EmailAdapter Interface
======================

The EmailAdapterInterface class defines an interface to send email messages
while shielding the Flask-User code from the underlying implementation.

.. autoclass:: flask_user.email_adapters.email_adapter_interface.EmailAdapterInterface
    :special-members: __init__

.. tip::

    ::

        def __init__(self, app):
            self.app = app
            self.sender_name = self.app.user_manager.USER_EMAIL_SENDER_NAME
            self.sender_email = self.app.user_manager.USER_EMAIL_SENDER_EMAIL

        def send_email_message(...):
            # use self.sender_name and self.sender_email here...

``send_email_message`` signature
--------------------------------

.. code-block:: python

    def send_email_message(self, recipient, subject, html_message, text_message,
                           sender_email, sender_name,
                           reply_to=None, headers=None):

Parameters:

- **recipient** -- Email address or tuple of (Name, Email-address).
- **subject** -- Subject line.
- **html_message** -- The message body in HTML.
- **text_message** -- The message body in plain text.
- **sender_email** -- Sender's email address.
- **sender_name** -- Sender's display name.
- **reply_to** (*str, optional*) -- Reply-to email address.
  When ``None`` (default), no Reply-To header is added.
- **headers** (*dict, optional*) -- Dictionary of custom headers
  (``{header_name: header_value}``). When ``None`` (default), no extra
  headers are added.

.. _CustomEmailAdapters:

Implementing a CustomEmailAdapter
---------------------------------
You can write you own EmailAdapter implementation by defining a CustomEmailAdapter class
and configure Flask-User to use this class like so::

    # Define a CustomEmailAdapter
    from flask_user.email_adapters import EmailAdapterInterface
    class CustomEmailAdapter(EmailAdapterInterface):

        def send_email_message(self, recipient, subject, html_message, text_message,
                               sender_email, sender_name,
                               reply_to=None, headers=None):
            # Build your message using reply_to and headers as needed
            ...

    # Setup Flask-User
    user_manager = UserManager(app, db, User)

    # Customize Flask-User
    user_manager.email_adapter = CustomEmailAdapter(app)

For an example, see `the SMTPEmailAdapter() implementation <https://github.com/lingthio/Flask-User/blob/master/flask_user/email_adapters/smtp_email_adapter.py>`_.
