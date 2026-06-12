"""Tests for unified feature-gate behavior.

Verify that disabling a feature flag consistently blocks access at all layers:
route stub, view, and form validation.  When a feature is off:
- GET  requests to the feature URL must return 404.
- POST requests to the feature URL must return 404.
- Templates must not render links to the disabled feature.
"""

import datetime
from flask import url_for

from .utils import utils_prepare_user


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _assert_404(client, url, method='GET', **kwargs):
    """Assert that requesting *url* returns HTTP 404."""
    if method == 'GET':
        response = client.get(url, follow_redirects=False)
    else:
        response = client.post(url, data=kwargs, follow_redirects=False)
    assert response.status_code == 404, \
        f"{method} {url} expected 404, got {response.status_code}"
    return response


def _login(client, username, password):
    url = url_for('user.login')
    response = client.post(url, data=dict(username=username, password=password),
                           follow_redirects=True)
    assert response.status_code == 200


def _logout(client):
    client.get(url_for('user.logout'), follow_redirects=True)


# ---------------------------------------------------------------------------
# USER_ENABLE_REGISTER = False
# ---------------------------------------------------------------------------

class TestRegisterDisabled:
    """When USER_ENABLE_REGISTER=False the register entry-point must be fully blocked."""

    def test_register_get_returns_404(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_REGISTER
        try:
            um.USER_ENABLE_REGISTER = False
            _assert_404(client.client, url_for('user.register'))
        finally:
            um.USER_ENABLE_REGISTER = saved

    def test_register_post_returns_404(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_REGISTER
        try:
            um.USER_ENABLE_REGISTER = False
            _assert_404(client.client, url_for('user.register'),
                        method='POST',
                        email='hacker@example.com',
                        password='Password1')
        finally:
            um.USER_ENABLE_REGISTER = saved

    def test_login_page_hides_register_link(self, app, client):
        """Login template must not show the "Register" link when registration is off."""
        um = app.user_manager
        saved = um.USER_ENABLE_REGISTER
        try:
            um.USER_ENABLE_REGISTER = False
            url = url_for('user.login')
            response = client.client.get(url)
            assert response.status_code == 200
            assert b'New here? Register' not in response.data
        finally:
            um.USER_ENABLE_REGISTER = saved


# ---------------------------------------------------------------------------
# USER_ENABLE_FORGOT_PASSWORD = False
# ---------------------------------------------------------------------------

class TestForgotPasswordDisabled:
    """When USER_ENABLE_FORGOT_PASSWORD=False the forgot/reset-password entry-points
    must be fully blocked."""

    def test_forgot_password_get_returns_404(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            _assert_404(client.client, url_for('user.forgot_password'))
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved

    def test_forgot_password_post_returns_404(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            _assert_404(client.client, url_for('user.forgot_password'),
                        method='POST', email='someone@example.com')
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved

    def test_reset_password_get_returns_404(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            _assert_404(client.client,
                        url_for('user.reset_password', token='dummy-token'))
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved

    def test_reset_password_post_returns_404(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            _assert_404(client.client,
                        url_for('user.reset_password', token='dummy-token'),
                        method='POST',
                        new_password='NewPass1', retype_password='NewPass1')
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved

    def test_login_page_hides_forgot_password_link(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            url = url_for('user.login')
            response = client.client.get(url)
            assert response.status_code == 200
            assert b'Forgot your Password' not in response.data
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved


# ---------------------------------------------------------------------------
# USER_ENABLE_CHANGE_USERNAME = False
# ---------------------------------------------------------------------------

class TestChangeUsernameDisabled:
    """When USER_ENABLE_CHANGE_USERNAME=False the change-username entry-point
    must be fully blocked."""

    def test_change_username_get_returns_404(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        saved = um.USER_ENABLE_CHANGE_USERNAME
        try:
            _login(client.client, user.username, 'Password1')
            um.USER_ENABLE_CHANGE_USERNAME = False
            _assert_404(client.client, url_for('user.change_username'))
        finally:
            um.USER_ENABLE_CHANGE_USERNAME = saved
            _logout(client.client)

    def test_change_username_post_returns_404(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        saved = um.USER_ENABLE_CHANGE_USERNAME
        try:
            _login(client.client, user.username, 'Password1')
            um.USER_ENABLE_CHANGE_USERNAME = False
            _assert_404(client.client, url_for('user.change_username'),
                        method='POST',
                        new_username='newname', old_password='Password1')
        finally:
            um.USER_ENABLE_CHANGE_USERNAME = saved
            _logout(client.client)

    def test_edit_profile_hides_change_username_link(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        saved = um.USER_ENABLE_CHANGE_USERNAME
        try:
            _login(client.client, user.username, 'Password1')
            um.USER_ENABLE_CHANGE_USERNAME = False
            url = url_for('user.edit_user_profile')
            response = client.client.get(url, follow_redirects=True)
            assert response.status_code == 200
            assert b'Change username' not in response.data
        finally:
            um.USER_ENABLE_CHANGE_USERNAME = saved
            _logout(client.client)


# ---------------------------------------------------------------------------
# Cascaded disable:  USER_ENABLE_EMAIL=False  =>  USER_ENABLE_FORGOT_PASSWORD
#                    is force-disabled at init time.
# Here we simulate the cascaded state by setting both flags directly.
# ---------------------------------------------------------------------------

class TestCascadeDisable:
    """Verify that when USER_ENABLE_EMAIL is off and USER_ENABLE_FORGOT_PASSWORD
    is also off (as the cascade would set it), forgot-password is fully blocked."""

    def test_cascade_email_off_blocks_forgot_password(self, app, client):
        um = app.user_manager
        saved_email = um.USER_ENABLE_EMAIL
        saved_fp = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_EMAIL = False
            um.USER_ENABLE_FORGOT_PASSWORD = False
            _assert_404(client.client, url_for('user.forgot_password'))
            _assert_404(client.client, url_for('user.forgot_password'),
                        method='POST', email='x@example.com')
        finally:
            um.USER_ENABLE_EMAIL = saved_email
            um.USER_ENABLE_FORGOT_PASSWORD = saved_fp


# ---------------------------------------------------------------------------
# Form-level guard: even if the route stub is somehow bypassed and the view
# renders, the form validate() must still reject submissions for disabled
# features.
# ---------------------------------------------------------------------------

class TestFormGuards:
    """Form.validate() must return False when the parent feature is disabled."""

    def test_register_form_rejects_when_disabled(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_REGISTER
        try:
            um.USER_ENABLE_REGISTER = False
            with app.test_request_context('/user/register', method='POST',
                                          data={'email': 'x@x.com',
                                                'password': 'Password1'}):
                form = um.RegisterFormClass()
                assert form.validate() is False
        finally:
            um.USER_ENABLE_REGISTER = saved

    def test_forgot_password_form_rejects_when_disabled(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            with app.test_request_context('/user/forgot-password', method='POST',
                                          data={'email': 'x@x.com'}):
                form = um.ForgotPasswordFormClass()
                assert form.validate() is False
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved

    def test_change_username_form_rejects_when_disabled(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        saved = um.USER_ENABLE_CHANGE_USERNAME
        try:
            _login(client.client, user.username, 'Password1')
            um.USER_ENABLE_CHANGE_USERNAME = False
            with app.test_request_context('/user/change-username', method='POST',
                                          data={'new_username': 'newname',
                                                'old_password': 'Password1'}):
                form = um.ChangeUsernameFormClass()
                assert form.validate() is False
        finally:
            um.USER_ENABLE_CHANGE_USERNAME = saved
            _logout(client.client)

    def test_reset_password_form_rejects_when_disabled(self, app, client):
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            with app.test_request_context('/user/reset-password/dummy',
                                          method='POST',
                                          data={'new_password': 'Password1',
                                                'retype_password': 'Password1'}):
                form = um.ResetPasswordFormClass()
                assert form.validate() is False
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved


# ---------------------------------------------------------------------------
# Sanity: make sure login still works when features around it are disabled.
# Login itself should never be disabled by these flags.
# ---------------------------------------------------------------------------

class TestLoginAlwaysAvailable:
    """Login must remain accessible regardless of the feature flags above."""

    def test_login_works_when_register_disabled(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        saved = um.USER_ENABLE_REGISTER
        try:
            um.USER_ENABLE_REGISTER = False
            url = url_for('user.login')
            response = client.client.get(url)
            assert response.status_code == 200
            response = client.client.post(url, data=dict(
                username=user.username, password='Password1'),
                follow_redirects=True)
            assert response.status_code == 200
            assert b'You have signed in successfully' in response.data
        finally:
            um.USER_ENABLE_REGISTER = saved
            _logout(client.client)

    def test_login_works_when_forgot_password_disabled(self, app, client):
        user = utils_prepare_user(app)
        um = app.user_manager
        saved = um.USER_ENABLE_FORGOT_PASSWORD
        try:
            um.USER_ENABLE_FORGOT_PASSWORD = False
            url = url_for('user.login')
            response = client.client.post(url, data=dict(
                username=user.username, password='Password1'),
                follow_redirects=True)
            assert response.status_code == 200
            assert b'You have signed in successfully' in response.data
        finally:
            um.USER_ENABLE_FORGOT_PASSWORD = saved
            _logout(client.client)
