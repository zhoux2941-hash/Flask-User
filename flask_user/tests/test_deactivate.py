import datetime

from flask import url_for

from .utils import utils_prepare_user


def test_deactivate_account_view_get(app, client):
    """GET deactivate account page renders form without errors."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True

    # Login
    client.login(username=user.username, password='Password1')

    # GET deactivate page
    url = url_for('user.deactivate_account')
    client.get_valid_page(url)

    # Cleanup
    client.logout()


def test_deactivate_account_view_post_invalid_password(app, client):
    """POST with wrong password shows error and user stays active."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True

    # Login
    client.login(username=user.username, password='Password1')

    # POST with wrong password
    url = url_for('user.deactivate_account')
    client.post_invalid_form(url, 'Password is incorrect', password='WrongPassword1')

    # Verify user is still active
    assert user.active is True

    # Cleanup
    client.logout()


def test_deactivate_account_view_post_valid(app, client):
    """POST with correct password deactivates the user account."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True

    # Login
    client.login(username=user.username, password='Password1')

    # POST with correct password (this also logs out the user)
    url = url_for('user.deactivate_account')
    client.post_valid_form(url, password='Password1')

    # Verify user is deactivated
    assert user.active is False

    # Restore
    user.active = True
    um.db_manager.db_adapter.commit()


def test_deactivate_disabled_returns_404(app, client):
    """Deactivate URL returns 404 when feature is disabled."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = False

    # Login
    client.login(username=user.username, password='Password1')

    # GET deactivate page should return 404
    url = url_for('user.deactivate_account')
    response = client.client.get(url, follow_redirects=True)
    assert response.status_code == 404

    # Cleanup
    client.logout()

    # Restore
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True


def test_reactivate_account_view_valid_token(app, client):
    """GET reactivate with valid token reactivates the user account."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True

    # Deactivate user directly
    user.active = False
    um.db_manager.db_adapter.commit()

    # Generate reactivation token
    token = um.generate_token(user.id)

    # GET reactivate page with valid token
    url = url_for('user.reactivate_account', token=token)
    client.get_valid_page(url)

    # Verify user is reactivated
    assert user.active is True


def test_reactivate_account_view_invalid_token(app, client):
    """GET reactivate with invalid token shows error."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True

    # GET reactivate page with invalid token
    url = url_for('user.reactivate_account', token='INVALID_TOKEN')
    client.get_invalid_page(url, 'Your reactivation token is invalid or has expired')


def test_inactive_user_login_message_with_deactivate_enabled(app, client):
    """Inactive user login shows enhanced message when deactivate feature is enabled."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True
    um.USER_ENABLE_EMAIL = True
    um.USER_ENABLE_USERNAME = True

    # Ensure not logged in
    client.logout()

    # Deactivate user
    user.active = False
    um.db_manager.db_adapter.commit()

    # Attempt login
    url = url_for('user.login')
    client.post_invalid_form(url, 'Check your email for a reactivation link',
        username=user.username, password='Password1')

    # Restore
    user.active = True
    um.db_manager.db_adapter.commit()


def test_inactive_user_login_message_without_deactivate(app, client):
    """Inactive user login shows original message when deactivate feature is disabled."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = False
    um.USER_ENABLE_EMAIL = True
    um.USER_ENABLE_USERNAME = True

    # Ensure not logged in
    client.logout()

    # Deactivate user
    user.active = False
    um.db_manager.db_adapter.commit()

    # Attempt login
    url = url_for('user.login')
    client.post_invalid_form(url, 'Your account has not been enabled.',
        username=user.username, password='Password1')

    # Restore
    user.active = True
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True
    um.db_manager.db_adapter.commit()


def test_deactivate_reactivate_full_flow(app, client):
    """End-to-end: login, deactivate, login fails, reactivate via token, login succeeds."""
    user = utils_prepare_user(app)
    um = app.user_manager
    um.USER_ENABLE_DEACTIVATE_ACCOUNT = True
    um.USER_ENABLE_EMAIL = True
    um.USER_ENABLE_USERNAME = True

    # Step 1: Login and deactivate
    client.login(username=user.username, password='Password1')
    url = url_for('user.deactivate_account')
    client.post_valid_form(url, password='Password1')
    assert user.active is False

    # Step 2: Attempt login - should fail
    url = url_for('user.login')
    client.post_invalid_form(url, 'Your account has not been enabled.',
        username=user.username, password='Password1')

    # Step 3: Reactivate via token
    token = um.generate_token(user.id)
    url = url_for('user.reactivate_account', token=token)
    client.get_valid_page(url)
    assert user.active is True

    # Step 4: Login should succeed
    url = url_for('user.login')
    client.post_valid_form(url, username=user.username, password='Password1')

    # Cleanup
    client.logout()
