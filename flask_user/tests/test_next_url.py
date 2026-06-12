"""Tests for the next/reg_next safe redirect URL chain.

Verifies that:
- _get_safe_next_url reads from request.args, then request.form, then default
- make_safe_url strips scheme and netloc (open-redirect prevention)
- Every auth view preserves the redirect destination across POST
- External URLs submitted as ``next`` are never redirected to
"""

import datetime

import pytest
from flask import url_for

from .utils import utils_prepare_user


# ---------------------------------------------------------------------------
# _get_safe_next_url / make_safe_url unit tests
# ---------------------------------------------------------------------------

class TestMakeSafeUrl:
    """make_safe_url strips scheme and netloc from URLs."""

    def test_strips_external_url(self, app):
        um = app.user_manager
        assert um.make_safe_url('https://evil.com/phishing') == '/phishing'

    def test_strips_scheme_keeps_query(self, app):
        um = app.user_manager
        assert um.make_safe_url('https://evil.com/path?q=1') == '/path?q=1'

    def test_preserves_relative_url(self, app):
        um = app.user_manager
        assert um.make_safe_url('/user/profile') == '/user/profile'

    def test_preserves_relative_url_with_query(self, app):
        um = app.user_manager
        assert um.make_safe_url('/search?q=test') == '/search?q=test'

    def test_strips_javascript_scheme(self, app):
        um = app.user_manager
        result = um.make_safe_url('javascript:alert(1)')
        # After stripping scheme the result is just the path portion
        assert 'javascript' not in result


# ---------------------------------------------------------------------------
# Login view — next URL preservation
# ---------------------------------------------------------------------------

class TestLoginNextUrl:
    """login_view should redirect to ``next`` whether it arrives via query
    string or form hidden field."""

    def test_login_post_preserves_next_from_form_data(self, app, client):
        """POST /user/login with next in form body (not query string)
        should redirect to the next URL."""
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = False

        url = url_for('user.login')
        response = client.client.post(url, data={
            'username': user.username,
            'password': 'Password1',
            'next': '/user/profile',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/profile' in response.headers['Location']

    def test_login_post_preserves_next_from_query_string(self, app, client):
        """POST /user/login?next=/profile should redirect to /profile."""
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = False

        url = url_for('user.login', next='/user/profile')
        response = client.client.post(url, data={
            'username': user.username,
            'password': 'Password1',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/profile' in response.headers['Location']

    def test_login_falls_back_to_default_when_no_next(self, app, client):
        """POST /user/login without next should redirect to /."""
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = False

        url = url_for('user.login')
        response = client.client.post(url, data={
            'username': user.username,
            'password': 'Password1',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert response.headers['Location'].endswith('/')

    def test_login_blocks_open_redirect(self, app, client):
        """External URL in ``next`` should have host stripped before redirect."""
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = False

        url = url_for('user.login')
        response = client.client.post(url, data={
            'username': user.username,
            'password': 'Password1',
            'next': 'https://evil.com/steal-credentials',
        }, follow_redirects=False)
        assert response.status_code == 302
        location = response.headers['Location']
        assert 'evil.com' not in location
        # Path portion is preserved but host is stripped
        assert '/steal-credentials' in location

    def test_login_get_renders_next_hidden_field(self, app, client):
        """GET /user/login?next=/foo should include next in hidden field."""
        utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_AUTO_LOGIN_AT_LOGIN = False

        # Ensure we are logged out before testing the GET page
        client.client.get(url_for('user.logout'))

        url = url_for('user.login', next='/foo')
        response = client.client.get(url)
        assert response.status_code == 200
        assert b'name="next"' in response.data
        assert b'/foo' in response.data


# ---------------------------------------------------------------------------
# Register view — reg_next URL preservation
# ---------------------------------------------------------------------------

class TestRegisterNextUrl:
    """register_view should redirect to ``reg_next`` whether it arrives via
    query string or form hidden field."""

    def test_register_post_preserves_reg_next_from_form_data(self, app, client):
        """POST /user/register with reg_next in form body should redirect there."""
        utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_CONFIRM_EMAIL = False
        um.USER_AUTO_LOGIN_AFTER_REGISTER = True
        um.USER_REQUIRE_INVITATION = False
        um.USER_REQUIRE_RETYPE_PASSWORD = False
        um.USER_ENABLE_USERNAME = False
        um.USER_ENABLE_EMAIL = True

        url = url_for('user.register')
        response = client.client.post(url, data={
            'email': 'reg_next_form@example.com',
            'password': 'Password1',
            'reg_next': '/user/dashboard',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/dashboard' in response.headers['Location']

    def test_register_post_preserves_reg_next_from_query(self, app, client):
        """POST /user/register?reg_next=/dashboard should redirect there."""
        utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_CONFIRM_EMAIL = False
        um.USER_AUTO_LOGIN_AFTER_REGISTER = True
        um.USER_REQUIRE_INVITATION = False
        um.USER_REQUIRE_RETYPE_PASSWORD = False
        um.USER_ENABLE_USERNAME = False
        um.USER_ENABLE_EMAIL = True

        url = url_for('user.register', reg_next='/user/dashboard')
        response = client.client.post(url, data={
            'email': 'reg_next_qs@example.com',
            'password': 'Password1',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/dashboard' in response.headers['Location']

    def test_register_blocks_open_redirect_via_reg_next(self, app, client):
        """External URL in reg_next should have host stripped."""
        utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_CONFIRM_EMAIL = False
        um.USER_AUTO_LOGIN_AFTER_REGISTER = True
        um.USER_REQUIRE_INVITATION = False
        um.USER_REQUIRE_RETYPE_PASSWORD = False
        um.USER_ENABLE_USERNAME = False
        um.USER_ENABLE_EMAIL = True

        url = url_for('user.register')
        response = client.client.post(url, data={
            'email': 'reg_next_evil@example.com',
            'password': 'Password1',
            'reg_next': 'https://evil.com/phishing',
        }, follow_redirects=False)
        assert response.status_code == 302
        location = response.headers['Location']
        assert 'evil.com' not in location


# ---------------------------------------------------------------------------
# Change-password view — next URL preservation
# ---------------------------------------------------------------------------

class TestChangePasswordNextUrl:
    """change_password_view should redirect to ``next`` from form data."""

    def test_change_password_post_preserves_next(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = False
        um.USER_REQUIRE_RETYPE_PASSWORD = False

        # Login first
        client.client.post(url_for('user.login'), data={
            'username': user.username,
            'password': 'Password1',
        })

        url = url_for('user.change_password')
        response = client.client.post(url, data={
            'old_password': 'Password1',
            'new_password': 'Password1',
            'next': '/user/settings',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/settings' in response.headers['Location']


# ---------------------------------------------------------------------------
# Change-username view — next URL preservation
# ---------------------------------------------------------------------------

class TestChangeUsernameNextUrl:
    """change_username_view should redirect to ``next`` from form data."""

    def test_change_username_post_preserves_next(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = False

        # Login first
        client.client.post(url_for('user.login'), data={
            'username': user.username,
            'password': 'Password1',
        })

        url = url_for('user.change_username')
        response = client.client.post(url, data={
            'old_password': 'Password1',
            'new_username': 'nextuser',
            'next': '/user/profile',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/profile' in response.headers['Location']


# ---------------------------------------------------------------------------
# Reset-password view — next URL preservation
# ---------------------------------------------------------------------------

class TestResetPasswordNextUrl:
    """reset_password_view should redirect to ``next`` from form data."""

    def test_reset_password_post_preserves_next(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_AUTO_LOGIN_AFTER_RESET_PASSWORD = True
        um.USER_REQUIRE_RETYPE_PASSWORD = False

        token = um.token_manager.generate_token(user.id)
        url = url_for('user.reset_password', token=token)
        response = client.client.post(url, data={
            'new_password': 'Password1',
            'next': '/user/welcome',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/welcome' in response.headers['Location']

    def test_reset_password_blocks_open_redirect(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_AUTO_LOGIN_AFTER_RESET_PASSWORD = True
        um.USER_REQUIRE_RETYPE_PASSWORD = False

        token = um.token_manager.generate_token(user.id)
        url = url_for('user.reset_password', token=token)
        response = client.client.post(url, data={
            'new_password': 'Password1',
            'next': 'https://evil.com/reset',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert 'evil.com' not in response.headers['Location']


# ---------------------------------------------------------------------------
# Invite-user view — next URL preservation
# ---------------------------------------------------------------------------

class TestInviteUserNextUrl:
    """invite_user_view should redirect to ``next`` from form data."""

    def test_invite_user_post_preserves_next(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_CONFIRM_EMAIL = False
        um.USER_ENABLE_INVITE_USER = True

        # Login first
        client.client.post(url_for('user.login'), data={
            'username': user.username,
            'password': 'Password1',
        })

        url = url_for('user.invite_user')
        response = client.client.post(url, data={
            'email': 'invited_next_test@example.com',
            'next': '/user/members',
        }, follow_redirects=False)
        assert response.status_code == 302
        assert '/user/members' in response.headers['Location']
