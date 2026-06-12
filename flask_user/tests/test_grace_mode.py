"""Tests for the 'grace' mode of USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL.

Grace mode allows unconfirmed users to log in but blocks them from
sensitive views (those without @allow_unconfirmed_email), guiding
them to confirm their email.
"""
import datetime

from flask import url_for
from flask_login import login_user, logout_user

from flask_user import login_required, roles_accepted, roles_required, \
    allow_unconfirmed_email, confirm_email_required

from .utils import utils_prepare_user


def _save_original_settings(um):
    """Snapshot settings we will modify during tests."""
    return dict(
        allow_login=um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL,
        enable_email=um.USER_ENABLE_EMAIL,
        enable_confirm_email=um.USER_ENABLE_CONFIRM_EMAIL,
        enable_username=um.USER_ENABLE_USERNAME,
        enable_change_password=um.USER_ENABLE_CHANGE_PASSWORD,
        enable_change_username=um.USER_ENABLE_CHANGE_USERNAME,
        enable_multiple_emails=um.USER_ENABLE_MULTIPLE_EMAILS,
        enable_invite_user=um.USER_ENABLE_INVITE_USER,
        unconfirmed_endpoint=um.USER_UNCONFIRMED_EMAIL_ENDPOINT,
        user_email_class=um.db_manager.UserEmailClass,
    )


def _restore_settings(um, saved):
    um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = saved['allow_login']
    um.USER_ENABLE_EMAIL = saved['enable_email']
    um.USER_ENABLE_CONFIRM_EMAIL = saved['enable_confirm_email']
    um.USER_ENABLE_USERNAME = saved['enable_username']
    um.USER_ENABLE_CHANGE_PASSWORD = saved['enable_change_password']
    um.USER_ENABLE_CHANGE_USERNAME = saved['enable_change_username']
    um.USER_ENABLE_MULTIPLE_EMAILS = saved['enable_multiple_emails']
    um.USER_ENABLE_INVITE_USER = saved['enable_invite_user']
    um.USER_UNCONFIRMED_EMAIL_ENDPOINT = saved['unconfirmed_endpoint']
    um.db_manager.UserEmailClass = saved['user_email_class']


def _force_logout(client):
    """Best-effort logout to avoid session pollution between tests."""
    try:
        client.post_valid_form(url_for('user.logout'))
    except Exception:
        pass


def test_grace_mode_login_allowed(app, client):
    """Unconfirmed users should be able to log in when grace mode is active."""
    user = utils_prepare_user(app)
    saved = _save_original_settings(app.user_manager)

    try:
        um = app.user_manager
        db_adapter = um.db_manager.db_adapter

        # Enable grace mode
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = True
        um.USER_ENABLE_USERNAME = True
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = 'grace'

        # Remove email confirmation
        user.email_confirmed_at = None
        db_adapter.commit()

        # Login should succeed (with grace mode)
        url = url_for('user.login')
        client.post_valid_form(url, username=user.username, password='Password1')

        # Restore email confirmation for other tests
        user.email_confirmed_at = datetime.datetime.utcnow()
        db_adapter.commit()
    finally:
        _force_logout(client)
        _restore_settings(app.user_manager, saved)


def test_grace_mode_sensitive_views_blocked(app, client):
    """Unconfirmed users in grace mode should be blocked from sensitive views."""
    user = utils_prepare_user(app)
    saved = _save_original_settings(app.user_manager)

    try:
        um = app.user_manager
        db_adapter = um.db_manager.db_adapter

        # Enable grace mode
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = True
        um.USER_ENABLE_USERNAME = True
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = 'grace'
        um.USER_ENABLE_CHANGE_PASSWORD = True
        um.USER_ENABLE_CHANGE_USERNAME = True
        um.USER_ENABLE_INVITE_USER = True

        # Remove email confirmation
        user.email_confirmed_at = None
        db_adapter.commit()

        # Log in (should succeed in grace mode)
        url = url_for('user.login')
        client.post_valid_form(url, username=user.username, password='Password1')

        # Sensitive views should be blocked with the "not yet been confirmed" message
        client.get_invalid_page(url_for('user.change_password'),
                                'Your email address has not yet been confirmed')

        client.get_invalid_page(url_for('user.edit_user_profile'),
                                'Your email address has not yet been confirmed')

        # Restore email confirmation
        user.email_confirmed_at = datetime.datetime.utcnow()
        db_adapter.commit()
    finally:
        _force_logout(client)
        _restore_settings(app.user_manager, saved)


def test_grace_mode_safe_views_accessible(app, client):
    """Unconfirmed users in grace mode should access safe (allow_unconfirmed_email) views."""
    user = utils_prepare_user(app)
    saved = _save_original_settings(app.user_manager)

    try:
        um = app.user_manager
        db_adapter = um.db_manager.db_adapter

        # Enable grace mode
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = True
        um.USER_ENABLE_USERNAME = True
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = 'grace'
        um.USER_ENABLE_MULTIPLE_EMAILS = True

        # Set UserEmailClass so manage_emails works
        UserEmail = app.UserEmailClass
        um.db_manager.UserEmailClass = UserEmail

        # Remove email confirmation
        user.email_confirmed_at = None
        db_adapter.commit()

        # Log in
        url = url_for('user.login')
        client.post_valid_form(url, username=user.username, password='Password1')

        # manage_emails should be accessible (decorated with @allow_unconfirmed_email)
        url_manage = url_for('user.manage_emails')
        client.get_valid_page(url_manage)

        # resend_email_confirmation is a public view, always accessible
        url_resend = url_for('user.resend_email_confirmation')
        client.get_valid_page(url_resend)

        # Restore
        user.email_confirmed_at = datetime.datetime.utcnow()
        db_adapter.commit()
    finally:
        _force_logout(client)
        _restore_settings(app.user_manager, saved)


def test_grace_mode_confirmed_user_unrestricted(app, client):
    """Confirmed users should have full access even in grace mode."""
    user = utils_prepare_user(app)
    saved = _save_original_settings(app.user_manager)

    try:
        um = app.user_manager
        db_adapter = um.db_manager.db_adapter

        # Enable grace mode
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = True
        um.USER_ENABLE_USERNAME = True
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = 'grace'
        um.USER_ENABLE_CHANGE_PASSWORD = True

        # Ensure email is confirmed
        user.email_confirmed_at = datetime.datetime.utcnow()
        db_adapter.commit()

        # Log in
        url = url_for('user.login')
        client.post_valid_form(url, username=user.username, password='Password1')

        # All views should be accessible
        client.get_valid_page(url_for('user.change_password'))
        client.get_valid_page(url_for('user.edit_user_profile'))

    finally:
        _force_logout(client)
        _restore_settings(app.user_manager, saved)


def test_strict_mode_unchanged(app, client):
    """With setting=False (default), unconfirmed users cannot log in."""
    user = utils_prepare_user(app)
    saved = _save_original_settings(app.user_manager)

    try:
        um = app.user_manager
        db_adapter = um.db_manager.db_adapter

        # Strict mode (default)
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = True
        um.USER_ENABLE_USERNAME = True
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = False

        # Remove email confirmation
        user.email_confirmed_at = None
        db_adapter.commit()

        # Login should be blocked
        url = url_for('user.login')
        client.post_invalid_form(url, 'Your email address has not yet been confirmed',
                                  username=user.username, password='Password1')

        # Restore
        user.email_confirmed_at = datetime.datetime.utcnow()
        db_adapter.commit()
    finally:
        _force_logout(client)
        _restore_settings(app.user_manager, saved)


def test_open_mode_unchanged(app, client):
    """With setting=True, unconfirmed users can log in.

    Note: setting=True only bypasses the login gate in _do_login_user().
    The @login_required decorator still checks confirmed email independently.
    App developers must also use @allow_unconfirmed_email on views they
    want unconfirmed users to access.
    """
    user = utils_prepare_user(app)
    saved = _save_original_settings(app.user_manager)

    try:
        um = app.user_manager
        db_adapter = um.db_manager.db_adapter

        # Fully open mode
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = True
        um.USER_ENABLE_USERNAME = True
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = True

        # Remove email confirmation
        user.email_confirmed_at = None
        db_adapter.commit()

        # Login should succeed (the login gate is bypassed)
        url = url_for('user.login')
        client.post_valid_form(url, username=user.username, password='Password1')

        # Restore
        user.email_confirmed_at = datetime.datetime.utcnow()
        db_adapter.commit()
    finally:
        _force_logout(client)
        _restore_settings(app.user_manager, saved)


def test_grace_mode_decorators(app, request):
    """Test decorator behavior under grace mode with mock users."""
    um = app.user_manager
    saved_allow = um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL

    try:
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = 'grace'

        # Setup view functions with decorators
        @login_required
        def login_required_view():
            return 'view'

        @roles_accepted('A', 'B')
        def roles_accepted_view():
            return 'view'

        @roles_required('A', 'B')
        def roles_required_view():
            return 'view'

        @allow_unconfirmed_email
        @login_required
        def allowed_view():
            return 'view'

        @confirm_email_required
        def strict_confirmed_view():
            return 'view'

        @allow_unconfirmed_email
        @confirm_email_required
        def allow_over_strict_view():
            return 'view'

        User = um.db_manager.UserClass
        role_a = um.db_manager.RoleClass(id=1, name='A')
        role_b = um.db_manager.RoleClass(id=2, name='B')

        user = User(id=1, password='abcdefgh', email_confirmed_at=None)
        user.roles = [role_a, role_b]

        with app.test_request_context():
            # --- Unauthenticated user: all decorators block ---
            assert login_required_view() != 'view'
            assert roles_accepted_view() != 'view'
            assert roles_required_view() != 'view'
            assert allowed_view() != 'view'
            assert strict_confirmed_view() != 'view'
            assert allow_over_strict_view() != 'view'

            # --- Logged in, unconfirmed email (grace mode) ---
            login_user(user)

            # Standard decorators: blocked (redirect to unconfirmed_email_view)
            assert login_required_view() != 'view'
            assert roles_accepted_view() != 'view'
            assert roles_required_view() != 'view'

            # @allow_unconfirmed_email: accessible
            assert allowed_view() == 'view'

            # @confirm_email_required: always blocked for unconfirmed
            assert strict_confirmed_view() != 'view'
            # even with @allow_unconfirmed_email, confirm_email_required is strict
            assert allow_over_strict_view() != 'view'

            # --- Logged in, confirmed email ---
            user.email_confirmed_at = datetime.datetime.utcnow()

            assert login_required_view() == 'view'
            assert roles_accepted_view() == 'view'
            assert roles_required_view() == 'view'
            assert allowed_view() == 'view'
            assert strict_confirmed_view() == 'view'
            assert allow_over_strict_view() == 'view'

            logout_user()
    finally:
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = saved_allow


def test_invalid_grace_setting(app):
    """ConfigError should be raised for invalid setting values."""
    from flask_user import ConfigError

    um = app.user_manager
    saved = um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL

    try:
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = 'invalid_value'
        try:
            um._check_settings(app)
            assert False, 'Expected ConfigError'
        except ConfigError as e:
            assert 'grace' in str(e)
    finally:
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = saved
