"""Tests for USER_LOGIN_IDENTIFIER_MODE setting.

Verifies that the three modes (username_only, email_only, username_or_email)
correctly control form fields, labels, user lookup, and error messages.
"""

from flask import url_for

import pytest

from .utils import utils_prepare_user


# ---------------------------------------------------------------------------
# Auto-derive from booleans (backward compatibility)
# ---------------------------------------------------------------------------

def test_auto_derive_username_only(app, client):
    """When mode is None and only USER_ENABLE_USERNAME is True, mode becomes 'username_only'."""
    um = app.user_manager
    # Restore state after test
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    orig_username = um.USER_ENABLE_USERNAME
    orig_email = um.USER_ENABLE_EMAIL
    try:
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = False
        um.USER_LOGIN_IDENTIFIER_MODE = None
        # Re-run the auto-derive logic
        app.user_manager._check_settings(app)
        assert um.USER_LOGIN_IDENTIFIER_MODE == 'username_only'
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode
        um.USER_ENABLE_USERNAME = orig_username
        um.USER_ENABLE_EMAIL = orig_email


def test_auto_derive_email_only(app, client):
    """When mode is None and only USER_ENABLE_EMAIL is True, mode becomes 'email_only'."""
    um = app.user_manager
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    orig_username = um.USER_ENABLE_USERNAME
    orig_email = um.USER_ENABLE_EMAIL
    try:
        um.USER_ENABLE_USERNAME = False
        um.USER_ENABLE_EMAIL = True
        um.USER_LOGIN_IDENTIFIER_MODE = None
        app.user_manager._check_settings(app)
        assert um.USER_LOGIN_IDENTIFIER_MODE == 'email_only'
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode
        um.USER_ENABLE_USERNAME = orig_username
        um.USER_ENABLE_EMAIL = orig_email


def test_auto_derive_username_or_email(app, client):
    """When mode is None and both booleans are True, mode becomes 'username_or_email'."""
    um = app.user_manager
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    orig_username = um.USER_ENABLE_USERNAME
    orig_email = um.USER_ENABLE_EMAIL
    try:
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_LOGIN_IDENTIFIER_MODE = None
        app.user_manager._check_settings(app)
        assert um.USER_LOGIN_IDENTIFIER_MODE == 'username_or_email'
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode
        um.USER_ENABLE_USERNAME = orig_username
        um.USER_ENABLE_EMAIL = orig_email


# ---------------------------------------------------------------------------
# Invalid mode values and mismatches
# ---------------------------------------------------------------------------

def test_invalid_mode_value(app, client):
    """An invalid mode string should raise ConfigError."""
    from flask_user import ConfigError
    um = app.user_manager
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'bogus_mode'
        with pytest.raises(ConfigError, match='not valid'):
            um._check_settings(app)
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode


def test_mode_username_only_requires_username_enabled(app, client):
    """username_only with USER_ENABLE_USERNAME=False should raise ConfigError."""
    from flask_user import ConfigError
    um = app.user_manager
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    orig_username = um.USER_ENABLE_USERNAME
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_only'
        um.USER_ENABLE_USERNAME = False
        with pytest.raises(ConfigError, match='USER_ENABLE_USERNAME'):
            um._check_settings(app)
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode
        um.USER_ENABLE_USERNAME = orig_username


def test_mode_email_only_requires_email_enabled(app, client):
    """email_only with USER_ENABLE_EMAIL=False should raise ConfigError."""
    from flask_user import ConfigError
    um = app.user_manager
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    orig_email = um.USER_ENABLE_EMAIL
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'email_only'
        um.USER_ENABLE_EMAIL = False
        with pytest.raises(ConfigError, match='USER_ENABLE_EMAIL'):
            um._check_settings(app)
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode
        um.USER_ENABLE_EMAIL = orig_email


def test_mode_username_or_email_requires_both(app, client):
    """username_or_email with only one boolean True should raise ConfigError."""
    from flask_user import ConfigError
    um = app.user_manager
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    orig_username = um.USER_ENABLE_USERNAME
    orig_email = um.USER_ENABLE_EMAIL
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_or_email'
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = False
        with pytest.raises(ConfigError, match='username_or_email'):
            um._check_settings(app)
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode
        um.USER_ENABLE_USERNAME = orig_username
        um.USER_ENABLE_EMAIL = orig_email


# ---------------------------------------------------------------------------
# Form field and label tests
# ---------------------------------------------------------------------------

def _make_login_form(app):
    """Create a LoginForm instance inside an app context."""
    from flask_user.forms import LoginForm
    with app.test_request_context():
        form = LoginForm()
    return form


def test_form_label_username_only(app, client):
    um = app.user_manager
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_only'
        form = _make_login_form(app)
        assert form.login_mode == 'username_only'
        assert form.username.label.text == 'Username'
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_form_label_email_only(app, client):
    um = app.user_manager
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'email_only'
        form = _make_login_form(app)
        assert form.login_mode == 'email_only'
        assert form.email.label.text == 'Email'
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_form_label_username_or_email(app, client):
    um = app.user_manager
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_or_email'
        form = _make_login_form(app)
        assert form.login_mode == 'username_or_email'
        assert form.username.label.text == 'Username or Email'
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


# ---------------------------------------------------------------------------
# login_identifier_field property
# ---------------------------------------------------------------------------

def test_login_identifier_field_username_only(app, client):
    um = app.user_manager
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_only'
        form = _make_login_form(app)
        assert form.login_identifier_field is form.username
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_login_identifier_field_email_only(app, client):
    um = app.user_manager
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'email_only'
        form = _make_login_form(app)
        assert form.login_identifier_field is form.email
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_login_identifier_field_username_or_email(app, client):
    um = app.user_manager
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_or_email'
        form = _make_login_form(app)
        assert form.login_identifier_field is form.username
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


# ---------------------------------------------------------------------------
# Successful login in each mode
# ---------------------------------------------------------------------------

def test_login_username_only_mode(app, client):
    um = app.user_manager
    user = utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_only'
        url = url_for('user.login')
        client.post_valid_form(url, username=user.username, password='Password1')
        client.post_valid_form(url_for('user.logout'))
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_login_email_only_mode(app, client):
    um = app.user_manager
    user = utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'email_only'
        url = url_for('user.login')
        client.post_valid_form(url, email=user.email, password='Password1')
        client.post_valid_form(url_for('user.logout'))
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_login_username_or_email_by_username(app, client):
    um = app.user_manager
    user = utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_or_email'
        url = url_for('user.login')
        client.post_valid_form(url, username=user.username, password='Password1')
        client.post_valid_form(url_for('user.logout'))
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_login_username_or_email_by_email(app, client):
    um = app.user_manager
    user = utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_or_email'
        url = url_for('user.login')
        # Log in using email in the username field (fallback lookup)
        client.post_valid_form(url, username=user.email, password='Password1')
        client.post_valid_form(url_for('user.logout'))
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


# ---------------------------------------------------------------------------
# Error messages in each mode
# ---------------------------------------------------------------------------

def test_error_messages_username_only(app, client):
    um = app.user_manager
    utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    orig_show = um.USER_SHOW_USERNAME_DOES_NOT_EXIST
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_only'
        url = url_for('user.login')

        # Generic error (SHOW_USERNAME_DOES_NOT_EXIST = False)
        um.USER_SHOW_USERNAME_DOES_NOT_EXIST = False
        client.post_invalid_form(url, 'Incorrect Username and/or Password',
                                 username='nonexistent', password='Password1')

        # Specific error (SHOW_USERNAME_DOES_NOT_EXIST = True)
        um.USER_SHOW_USERNAME_DOES_NOT_EXIST = True
        client.post_invalid_form(url, 'Username does not exist',
                                 username='nonexistent', password='Password1')
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig
        um.USER_SHOW_USERNAME_DOES_NOT_EXIST = orig_show


def test_error_messages_email_only(app, client):
    um = app.user_manager
    utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    orig_show = um.USER_SHOW_EMAIL_DOES_NOT_EXIST
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'email_only'
        url = url_for('user.login')

        # Generic error
        um.USER_SHOW_EMAIL_DOES_NOT_EXIST = False
        client.post_invalid_form(url, 'Incorrect Email and/or Password',
                                 email='nobody@example.com', password='Password1')

        # Specific error
        um.USER_SHOW_EMAIL_DOES_NOT_EXIST = True
        client.post_invalid_form(url, 'Email does not exist',
                                 email='nobody@example.com', password='Password1')
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig
        um.USER_SHOW_EMAIL_DOES_NOT_EXIST = orig_show


def test_error_messages_username_or_email(app, client):
    um = app.user_manager
    user = utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    orig_show_u = um.USER_SHOW_USERNAME_DOES_NOT_EXIST
    orig_show_e = um.USER_SHOW_EMAIL_DOES_NOT_EXIST
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_or_email'
        url = url_for('user.login')

        # Generic error
        um.USER_SHOW_USERNAME_DOES_NOT_EXIST = False
        um.USER_SHOW_EMAIL_DOES_NOT_EXIST = False
        client.post_invalid_form(url, 'Incorrect Username/Email and/or Password',
                                 username='nonexistent', password='Password1')

        # Specific error (either flag True triggers specific message)
        um.USER_SHOW_USERNAME_DOES_NOT_EXIST = True
        um.USER_SHOW_EMAIL_DOES_NOT_EXIST = True
        client.post_invalid_form(url, 'Incorrect Password',
                                 username=user.username, password='WrongPass1')
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig
        um.USER_SHOW_USERNAME_DOES_NOT_EXIST = orig_show_u
        um.USER_SHOW_EMAIL_DOES_NOT_EXIST = orig_show_e


# ---------------------------------------------------------------------------
# form.user is set after successful validation
# ---------------------------------------------------------------------------

def test_form_user_set_on_success(app, client):
    """LoginForm.validate() should set self.user on successful auth."""
    from flask_user.forms import LoginForm
    um = app.user_manager
    user = utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_or_email'
        with app.test_request_context(
                url_for('user.login'),
                method='POST',
                data={'username': user.username, 'password': 'Password1'}):
            form = LoginForm()
            assert form.validate() is True
            assert form.user is not None
            assert form.user.username == user.username
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig


def test_form_user_none_on_failure(app, client):
    """LoginForm.validate() should leave self.user as None on failed auth."""
    from flask_user.forms import LoginForm
    um = app.user_manager
    utils_prepare_user(app)
    orig = um.USER_LOGIN_IDENTIFIER_MODE
    try:
        um.USER_LOGIN_IDENTIFIER_MODE = 'username_only'
        with app.test_request_context(
                url_for('user.login'),
                method='POST',
                data={'username': 'nonexistent', 'password': 'Password1'}):
            form = LoginForm()
            assert form.validate() is False
            assert form.user is None
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig
