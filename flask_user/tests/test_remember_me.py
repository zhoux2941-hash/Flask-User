"""Tests for remember-me cookie handling with deleted users.

Regression tests for the bug where a stale remember-me cookie causes a 500
error (AttributeError on None.password) when the user has been deleted
from the database but their remember-me cookie is still valid.

The fix is in two places:
  1. UserMixin.get_user_by_token() -- short-circuits if user is None
  2. user_loader callback -- wraps call in try/except as defense-in-depth
"""

import datetime

from flask import url_for
from flask_login import login_user, current_user

from .utils import utils_prepare_user


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

# Counter to ensure unique usernames/emails across tests
_user_counter = 0

def _unique_suffix():
    global _user_counter
    _user_counter += 1
    return str(_user_counter)


def _create_temp_user(app):
    """Create a fresh user record for a single test.

    Uses a unique username and email (via an incrementing counter) so
    that multiple calls never collide on UNIQUE constraints.
    Returns the newly created User instance.
    """
    um = app.user_manager
    db = um.db_manager
    User = db.UserClass
    suffix = _unique_suffix()

    password_hash = um.hash_password('TempPassword1')
    user = User(
        username='temp_rm_user_' + suffix,
        email='temp_rm_' + suffix + '@example.com',
        password=password_hash,
        active=True,
        email_confirmed_at=datetime.datetime.utcnow(),
    )
    db.db_adapter.add_object(user)
    db.commit()
    return user


def _delete_user(app, user_id):
    """Permanently delete a user by primary key."""
    db = app.user_manager.db_manager
    user = db.get_user_by_id(user_id)
    if user:
        db.db_adapter.delete_object(user)
        db.commit()


# ---------------------------------------------------------------------------
# Unit tests -- UserMixin.get_user_by_token()
# ---------------------------------------------------------------------------

def test_get_user_by_token_returns_user_for_valid_token(app):
    """A valid token for an existing user should return that user."""
    user = utils_prepare_user(app)
    User = app.user_manager.db_manager.UserClass

    token = user.get_id()
    result = User.get_user_by_token(token)

    assert result is not None
    assert result.id == user.id
    assert result.username == user.username


def test_get_user_by_token_returns_none_for_deleted_user(app):
    """A valid token for a deleted user must return None -- not crash.

    This is the primary regression test for the stale-cookie bug.
    Before the fix, user_mixin.py accessed user.password[-8:] while
    user was None, raising AttributeError.
    """
    user = _create_temp_user(app)
    User = app.user_manager.db_manager.UserClass

    # Generate token while user still exists
    token = user.get_id()
    saved_user_id = user.id

    # Delete the user (simulating admin deletion)
    _delete_user(app, saved_user_id)

    # This call MUST NOT raise -- it must return None
    result = User.get_user_by_token(token)
    assert result is None


def test_get_user_by_token_returns_none_for_invalid_token(app):
    """A garbage or tampered token must return None gracefully."""
    utils_prepare_user(app)
    User = app.user_manager.db_manager.UserClass

    result = User.get_user_by_token('definitely-not-a-valid-token')
    assert result is None


def test_get_user_by_token_returns_none_for_expired_token(app):
    """An expired token must return None.

    We use expiration_in_seconds=-1 so any token is treated as expired.
    """
    user = utils_prepare_user(app)
    User = app.user_manager.db_manager.UserClass

    token = user.get_id()
    result = User.get_user_by_token(token, expiration_in_seconds=-1)
    assert result is None


def test_get_user_by_token_returns_none_for_nonexistent_id(app):
    """A valid token whose user_id has no matching record returns None."""
    um = app.user_manager
    utils_prepare_user(app)
    User = um.db_manager.UserClass

    # Build a token for a user_id that does not exist
    fake_token = um.generate_token(999999, 'xxxxxxxx')
    result = User.get_user_by_token(fake_token)
    assert result is None


def test_get_user_by_token_returns_none_for_wrong_password_suffix(app):
    """A token with a mismatched password suffix must return None.

    If the user changed their password after the token was issued,
    the last-8-chars of the password hash will differ, invalidating
    the token.
    """
    user = _create_temp_user(app)
    User = app.user_manager.db_manager.UserClass
    um = app.user_manager

    # Generate token with current password
    token = user.get_id()

    # Change the user password (last 8 chars of hash will differ)
    user.password = um.hash_password('NewPassword1')
    um.db_manager.db_adapter.save_object(user)
    um.db_manager.commit()

    # The old token should now be invalid
    result = User.get_user_by_token(token)
    assert result is None


# ---------------------------------------------------------------------------
# Unit tests -- user_loader callback
# ---------------------------------------------------------------------------

def test_user_loader_returns_user_for_valid_token(app):
    """The user_loader callback should return the user for a valid token."""
    user = utils_prepare_user(app)

    token = user.get_id()
    result = app.login_manager._user_callback(token)

    assert result is not None
    assert result.id == user.id


def test_user_loader_returns_none_for_deleted_user(app):
    """The user_loader must return None (not crash) for a deleted user."""
    user = _create_temp_user(app)
    token = user.get_id()
    saved_user_id = user.id

    _delete_user(app, saved_user_id)

    # Must return None, not raise an exception
    result = app.login_manager._user_callback(token)
    assert result is None


def test_user_loader_returns_none_for_invalid_token(app):
    """The user_loader callback must return None for a garbage token."""
    utils_prepare_user(app)

    result = app.login_manager._user_callback('invalid-token-value')
    assert result is None


def test_user_loader_handles_unexpected_exception(app):
    """The user_loader try/except catches unexpected exceptions.

    This tests the defense-in-depth wrapper in user_manager.py.
    We monkey-patch get_user_by_token to raise, then verify the
    user_loader catches it and returns None.
    """
    utils_prepare_user(app)
    User = app.user_manager.db_manager.UserClass

    original_method = User.get_user_by_token

    @classmethod
    def broken_get_user_by_token(cls, token, expiration_in_seconds=None):
        raise RuntimeError("""Simulated unexpected database error""")

    # Monkey-patch, test, then restore
    User.get_user_by_token = broken_get_user_by_token
    try:
        result = app.login_manager._user_callback('some-token')
        assert result is None, (
            """user_loader should return None when get_user_by_token raises"""
        )
    finally:
        User.get_user_by_token = original_method


# ---------------------------------------------------------------------------
# Integration test -- stale remember-me cookie with deleted user
# ---------------------------------------------------------------------------

def test_deleted_user_with_stale_remember_cookie_does_not_500(app):
    """Full integration: a stale remember-me cookie for a deleted user
    must not produce a 500 error.  The request should be treated as
    anonymous (Flask-Login redirects to the login page).

    Steps:
      1. Create a user and generate a remember-me token for them.
      2. Delete the user from the database.
      3. Make an HTTP request with the stale remember_token cookie.
      4. Assert the response is NOT a 500 error.
    """
    user = _create_temp_user(app)
    token = user.get_id()
    saved_user_id = user.id

    # Delete the user
    _delete_user(app, saved_user_id)

    # Set the remember-me cookie on the test client.
    # Flask-Login default cookie name is 'remember_token'.
    cookie_name = app.config.get('REMEMBER_COOKIE_NAME', 'remember_token')
    test_client = app.test_client()
    test_client.set_cookie(cookie_name, token, domain='localhost')

    # Make a request to a login-required page
    response = test_client.get('/user/profile')

    # Before the fix: AttributeError -> 500.
    # After the fix: anonymous -> redirect to login.
    assert response.status_code != 500, (
        """Stale remember-me cookie for deleted user caused a 500 error"""
    )
    assert response.status_code in (200, 302), (
        """Expected 200 or 302, got %d""" % response.status_code
    )
