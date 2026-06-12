"""Tests that verify the DbAdapterInterface "not-found" contract.

Every concrete adapter MUST return ``None`` from ``find_first_object``,
``ifind_first_object``, and ``get_object`` when no matching row exists.
None of these methods may raise an exception to signal "not found".

The tests below run against the SQLAlchemy adapter (the only backend
available in the CI test environment), but they codify the contract that
**all** backends -- Pynamo, Mongo, Flywheel -- must satisfy.
"""

import datetime
import pytest

from flask_user.db_adapters import DbAdapterInterface
from flask_user.db_adapters import SQLDbAdapter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_adapter(app):
    """Return the DbAdapter instance used by the application."""
    db_adapter = app.user_manager.db_manager.db_adapter
    assert isinstance(db_adapter, DbAdapterInterface), (
        "db_adapter must implement DbAdapterInterface"
    )
    return db_adapter


def _get_user_class(app):
    return app.user_manager.db_manager.UserClass


def _prepare_user(app):
    """Create (or fetch) a known user row and return it."""
    from .utils import utils_prepare_user
    return utils_prepare_user(app)


# ---------------------------------------------------------------------------
# Contract: find_first_object MUST return None on miss
# ---------------------------------------------------------------------------

class TestFindFirstObjectContract:

    def test_returns_none_when_no_match(self, app, client):
        """find_first_object returns None -- never raises -- on miss."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        _prepare_user(app)

        result = db_adapter.find_first_object(User, username='nonexistent_user_xyz')
        assert result is None, (
            "find_first_object must return None on miss, got %r" % result
        )

    def test_returns_object_when_found(self, app, client):
        """find_first_object returns the matching object on hit."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        user = _prepare_user(app)

        result = db_adapter.find_first_object(User, username=user.username)
        assert result is not None
        assert result.id == user.id

    def test_case_sensitive_miss(self, app, client):
        """find_first_object is case-sensitive: wrong case is a miss."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        user = _prepare_user(app)

        # Flip the case of the username
        wrong_case = user.username.swapcase()
        result = db_adapter.find_first_object(User, username=wrong_case)
        # With SQL + no collation, case-sensitive miss should return None
        # (username column has no NOCASE collation in the test app)
        assert result is None, (
            "find_first_object must be case-sensitive and return None for "
            "wrong-case lookup, got %r" % result
        )


# ---------------------------------------------------------------------------
# Contract: ifind_first_object MUST return None on miss
# ---------------------------------------------------------------------------

class TestIfindFirstObjectContract:

    def test_returns_none_when_no_match(self, app, client):
        """ifind_first_object returns None -- never raises -- on miss."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        _prepare_user(app)

        result = db_adapter.ifind_first_object(User, username='nonexistent_user_xyz')
        assert result is None, (
            "ifind_first_object must return None on miss, got %r" % result
        )

    def test_returns_none_when_no_match_email(self, app, client):
        """ifind_first_object on email returns None for nonexistent email."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        _prepare_user(app)

        result = db_adapter.ifind_first_object(User, email='nobody@nowhere.test')
        assert result is None, (
            "ifind_first_object(email=...) must return None on miss, got %r" % result
        )

    def test_case_insensitive_hit(self, app, client):
        """ifind_first_object matches regardless of case."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        user = _prepare_user(app)

        # Search with swapped case
        result = db_adapter.ifind_first_object(User, email=user.email.upper())
        assert result is not None, (
            "ifind_first_object must find the object regardless of case"
        )
        assert result.id == user.id

    def test_case_insensitive_hit_username(self, app, client):
        """ifind_first_object matches username regardless of case."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        user = _prepare_user(app)

        result = db_adapter.ifind_first_object(User, username=user.username.upper())
        assert result is not None, (
            "ifind_first_object must find by username regardless of case"
        )
        assert result.id == user.id


# ---------------------------------------------------------------------------
# Contract: get_object MUST return None on miss
# ---------------------------------------------------------------------------

class TestGetObjectContract:

    def test_returns_none_for_nonexistent_id(self, app, client):
        """get_object returns None -- never raises -- for a missing ID."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        _prepare_user(app)

        result = db_adapter.get_object(User, id=999999)
        assert result is None, (
            "get_object must return None for nonexistent ID, got %r" % result
        )

    def test_returns_object_when_found(self, app, client):
        """get_object returns the object for a valid ID."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        user = _prepare_user(app)

        result = db_adapter.get_object(User, id=user.id)
        assert result is not None
        assert result.id == user.id


# ---------------------------------------------------------------------------
# Contract: DBManager methods consume None stably
# ---------------------------------------------------------------------------

class TestDBManagerConsumesNone:
    """DBManager and its callers must handle adapter "None" gracefully."""

    def test_find_user_by_username_miss_returns_none(self, app, client):
        """DBManager.find_user_by_username returns None on miss."""
        db_manager = app.user_manager.db_manager
        _prepare_user(app)

        result = db_manager.find_user_by_username('nonexistent_user_xyz')
        assert result is None

    def test_find_user_by_username_case_insensitive(self, app, client):
        """DBManager.find_user_by_username is case-insensitive."""
        db_manager = app.user_manager.db_manager
        user = _prepare_user(app)

        result = db_manager.find_user_by_username(user.username.upper())
        assert result is not None
        assert result.id == user.id

    def test_username_is_available_for_nonexistent(self, app, client):
        """username_is_available returns True for a name that doesn't exist."""
        db_manager = app.user_manager.db_manager
        _prepare_user(app)

        with app.test_request_context():
            assert db_manager.username_is_available('brand_new_user_xyz') is True

    def test_username_not_available_for_existing(self, app, client):
        """username_is_available returns False for an existing user."""
        db_manager = app.user_manager.db_manager
        user = _prepare_user(app)

        with app.test_request_context():
            assert db_manager.username_is_available(user.username) is False
            # Case-insensitive: uppercase should also be "not available"
            assert db_manager.username_is_available(user.username.upper()) is False

    def test_get_user_and_email_by_email_miss(self, app, client):
        """get_user_and_user_email_by_email returns (None, None) on miss."""
        db_manager = app.user_manager.db_manager
        _prepare_user(app)

        user, user_email = db_manager.get_user_and_user_email_by_email(
            'nobody@nowhere.test'
        )
        assert user is None
        assert user_email is None

    def test_get_user_and_email_by_email_hit(self, app, client):
        """get_user_and_user_email_by_email returns (user, email) on hit."""
        db_manager = app.user_manager.db_manager
        user = _prepare_user(app)

        found_user, found_email = db_manager.get_user_and_user_email_by_email(
            user.email.upper()
        )
        assert found_user is not None
        assert found_user.id == user.id


# ---------------------------------------------------------------------------
# Contract: ifind mode switching
# ---------------------------------------------------------------------------

class TestIfindModeSwitching:
    """Verify that USER_IFIND_MODE='nocase_collation' delegates correctly."""

    def test_nocase_collation_mode_still_returns_none_on_miss(self, app, client):
        """With USER_IFIND_MODE='nocase_collation', ifind still returns None on miss."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        um = app.user_manager
        _prepare_user(app)

        # Only test this for SQL adapter (where nocase_collation is meaningful)
        if not isinstance(db_adapter, SQLDbAdapter):
            pytest.skip("nocase_collation mode only relevant for SQLDbAdapter")

        original_mode = um.USER_IFIND_MODE
        try:
            um.USER_IFIND_MODE = 'nocase_collation'
            result = db_adapter.ifind_first_object(User, email='nobody@nowhere.test')
            assert result is None, (
                "ifind_first_object with nocase_collation must return None on miss"
            )
        finally:
            um.USER_IFIND_MODE = original_mode

    def test_nocase_collation_mode_finds_existing(self, app, client):
        """With USER_IFIND_MODE='nocase_collation', ifind still finds existing objects."""
        db_adapter = _get_adapter(app)
        User = _get_user_class(app)
        um = app.user_manager
        user = _prepare_user(app)

        if not isinstance(db_adapter, SQLDbAdapter):
            pytest.skip("nocase_collation mode only relevant for SQLDbAdapter")

        original_mode = um.USER_IFIND_MODE
        try:
            um.USER_IFIND_MODE = 'nocase_collation'
            # The test User model uses collation='NOCASE' on email, so this
            # should find the user even with swapped case.
            result = db_adapter.ifind_first_object(User, email=user.email.upper())
            assert result is not None, (
                "ifind_first_object with nocase_collation must find existing user"
            )
            assert result.id == user.id
        finally:
            um.USER_IFIND_MODE = original_mode
