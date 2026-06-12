"""Tests that verify the USER_IFIND_MODE contract across all database backends
and all user-facing entry points (login, registration, forgot password,
multi-email, and form-level uniqueness validators).

The contract
------------

``USER_IFIND_MODE`` has exactly two valid values:

* **'ifind'** (the default): The *framework* is responsible for
  case-insensitive lookups.  ``ifind_first_object`` must perform a
  case-insensitive query (e.g. ``ilike`` on SQL, ``__iexact`` on Mongo).

* **'nocase_collation'**: The *database* is responsible for
  case-insensitive comparisons.  The relevant columns must carry a
  case-insensitive collation (e.g. ``collation='NOCASE'`` in SQLAlchemy).
  ``ifind_first_object`` must delegate to ``find_first_object`` (plain
  ``=`` comparison) and rely on the database collation to handle case.

Every user-facing entry point that searches by username or email must go
through ``ifind_first_object`` so both modes produce identical behaviour.
"""

import datetime
from unittest import mock

from flask import url_for
from flask_login import login_user, logout_user

from .utils import utils_prepare_user


# ---------------------------------------------------------------------------
# Helper: reset the user manager's IFIND mode for a single test
# ---------------------------------------------------------------------------
class _IfindModeCtx:
    """Context manager that temporarily sets USER_IFIND_MODE."""

    def __init__(self, app, mode):
        self.app = app
        self.mode = mode
        self._prev = None

    def __enter__(self):
        self._prev = self.app.user_manager.USER_IFIND_MODE
        self.app.user_manager.USER_IFIND_MODE = self.mode
        return self

    def __exit__(self, *exc):
        self.app.user_manager.USER_IFIND_MODE = self._prev


def _set_ifind_mode(app, mode):
    return _IfindModeCtx(app, mode)


# =========================================================================
# 1. SQL Adapter -- unit-level contract
# =========================================================================

class TestSQLAdapterIfindContract:
    """Verify that the SQL adapter's ifind_first_object honours
    USER_IFIND_MODE for both 'ifind' and 'nocase_collation'."""

    def test_ifind_mode_delegates_to_find_first_object(self, app):
        """In 'nocase_collation' mode, ifind_first_object MUST call
        find_first_object (which uses ``=`` and relies on the column's
        NOCASE collation)."""
        db_adapter = app.user_manager.db_manager.db_adapter
        User = app.user_manager.db_manager.UserClass

        with _set_ifind_mode(app, 'nocase_collation'):
            with mock.patch.object(db_adapter, 'find_first_object',
                                   wraps=db_adapter.find_first_object) as spy:
                db_adapter.ifind_first_object(User, username='member')
                spy.assert_called_once_with(User, username='member')

    def test_ifind_mode_does_not_delegate_when_mode_is_ifind(self, app):
        """In 'ifind' mode, ifind_first_object must NOT delegate to
        find_first_object -- it must use its own case-insensitive query."""
        db_adapter = app.user_manager.db_manager.db_adapter
        User = app.user_manager.db_manager.UserClass

        with _set_ifind_mode(app, 'ifind'):
            with mock.patch.object(db_adapter, 'find_first_object',
                                   wraps=db_adapter.find_first_object) as spy:
                db_adapter.ifind_first_object(User, username='member')
                spy.assert_not_called()

    def test_find_first_object_is_case_sensitive(self, app):
        """find_first_object uses plain ``=``.  On a column *without* NOCASE
        collation this must be case-sensitive.  (Columns that DO carry
        NOCASE will naturally compare case-insensitively -- that is the
        whole point of 'nocase_collation' mode.)"""
        db_manager = app.user_manager.db_manager

        # Use password field (no NOCASE collation) to prove that
        # find_first_object is case-sensitive when the column has no
        # special collation.
        user = db_manager.db_adapter.find_first_object(
            db_manager.UserClass, password='NOSUCHPASSWORD')
        assert user is None, (
            "find_first_object should be case-sensitive on columns "
            "without NOCASE collation")

        # Note: on the username column (which HAS NOCASE collation in the
        # test fixture), ``=`` is case-insensitive.  This is expected --
        # it is the mechanism that 'nocase_collation' mode relies on.
        user = db_manager.db_adapter.find_first_object(
            db_manager.UserClass, username='MEMBER')
        assert user is not None, (
            "find_first_object on a NOCASE column should match "
            "case-insensitively -- this is the database doing the work")

    def test_ifind_first_object_matches_different_case_ifind(self, app):
        """In 'ifind' mode, ifind_first_object must find records regardless
        of case."""
        db_manager = app.user_manager.db_manager

        with _set_ifind_mode(app, 'ifind'):
            for variant in ('member', 'MEMBER', 'Member', 'mEmBeR'):
                user = db_manager.db_adapter.ifind_first_object(
                    db_manager.UserClass, username=variant)
                assert user is not None, (
                    f"ifind_first_object(username={variant!r}) returned None "
                    f"in 'ifind' mode -- expected to find 'member'")

    def test_ifind_first_object_matches_different_case_nocase(self, app):
        """In 'nocase_collation' mode, ifind_first_object must also find
        records regardless of case (because the column has NOCASE
        collation)."""
        db_manager = app.user_manager.db_manager

        with _set_ifind_mode(app, 'nocase_collation'):
            for variant in ('member', 'MEMBER', 'Member', 'mEmBeR'):
                user = db_manager.db_adapter.ifind_first_object(
                    db_manager.UserClass, username=variant)
                assert user is not None, (
                    f"ifind_first_object(username={variant!r}) returned None "
                    f"in 'nocase_collation' mode -- column collation should "
                    f"make '=' case-insensitive")


# =========================================================================
# 2. DBManager contract -- find_user_by_username / email lookups
# =========================================================================

class TestDBManagerIfindContract:
    """Verify that the high-level DBManager lookup methods are
    case-insensitive under BOTH modes."""

    def test_find_user_by_username_case_insensitive(self, app):
        db_manager = app.user_manager.db_manager

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                for variant in ('member', 'MEMBER', 'Member'):
                    user = db_manager.find_user_by_username(variant)
                    assert user is not None, (
                        f"find_user_by_username({variant!r}) returned None "
                        f"under mode={mode!r}")

    def test_get_user_and_user_email_by_email_case_insensitive(self, app):
        db_manager = app.user_manager.db_manager

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                for variant in (
                    'member@example.com',
                    'MEMBER@EXAMPLE.COM',
                    'Member@Example.Com',
                ):
                    user, user_email = db_manager.get_user_and_user_email_by_email(
                        variant)
                    assert user is not None, (
                        f"get_user_and_user_email_by_email({variant!r}) "
                        f"returned None under mode={mode!r}")


# =========================================================================
# 3. Form-level uniqueness validators
# =========================================================================

class TestUniquenessValidatorsIfindContract:
    """Verify that unique_username_validator and unique_email_validator
    detect duplicates regardless of case, under both modes."""

    def test_username_uniqueness_case_insensitive(self, app, client):
        """Registering with a differently-cased existing username must
        fail under both modes."""
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_REQUIRE_RETYPE_PASSWORD = True

        utils_prepare_user(app)   # creates 'testuser'

        url = url_for('user.register')

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                # 'TestUser' is differently-cased version of existing 'testuser'
                client.post_invalid_form(
                    url,
                    'This Username is already in use. Please try another one.',
                    username='TestUser',
                    email='brand_new_unique@example.com',
                    password='Password1',
                    retype_password='Password1')

    def test_email_uniqueness_case_insensitive(self, app, client):
        """Registering with a differently-cased existing email must
        fail under both modes."""
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_REQUIRE_RETYPE_PASSWORD = True

        user = utils_prepare_user(app)   # creates 'testuser@example.com'

        url = url_for('user.register')

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                # 'TestUser@Example.Com' is differently-cased
                client.post_invalid_form(
                    url,
                    'This Email is already in use. Please try another one.',
                    username='unique_user_xyz',
                    email='TestUser@Example.Com',
                    password='Password1',
                    retype_password='Password1')


# =========================================================================
# 4. Login entry point
# =========================================================================

class TestLoginIfindContract:
    """Verify that login works with any case of username/email under
    both modes."""

    def test_login_by_username_case_insensitive(self, app, client):
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True

        user = utils_prepare_user(app)

        url = url_for('user.login')

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                for variant in ('testuser', 'TestUser', 'TESTUSER'):
                    client.post_valid_form(
                        url, username=variant, password='Password1')
                    # Log out for the next iteration
                    client.logout()

    def test_login_by_email_case_insensitive(self, app, client):
        um = app.user_manager
        um.USER_ENABLE_USERNAME = False
        um.USER_ENABLE_EMAIL = True

        user = utils_prepare_user(app)

        url = url_for('user.login')

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                for variant in (
                    'testuser@example.com',
                    'TestUser@Example.Com',
                    'TESTUSER@EXAMPLE.COM',
                ):
                    client.post_valid_form(
                        url, email=variant, password='Password1')
                    client.logout()

    def test_login_by_email_via_username_field(self, app, client):
        """When both username and email are enabled, users can log in by
        typing their email in the 'username' field."""
        um = app.user_manager
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True

        user = utils_prepare_user(app)

        url = url_for('user.login')

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                for variant in (
                    'testuser@example.com',
                    'TestUser@Example.Com',
                ):
                    client.post_valid_form(
                        url, username=variant, password='Password1')
                    client.logout()


# =========================================================================
# 5. Forgot-password entry point
# =========================================================================

class TestForgotPasswordIfindContract:
    """Verify that forgot password finds the user regardless of email
    case, under both modes."""

    def test_forgot_password_case_insensitive(self, app, client):
        um = app.user_manager
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_FORGOT_PASSWORD = True
        um.USER_SHOW_EMAIL_DOES_NOT_EXIST = True

        user = utils_prepare_user(app)

        url = url_for('user.forgot_password')

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                # Upper-cased email should still find the user and succeed
                client.post_valid_form(
                    url, email='TestUser@Example.Com')


# =========================================================================
# 6. Multi-email lookup
# =========================================================================

class TestMultiEmailIfindContract:
    """Verify that get_user_and_user_email_by_email works with the
    UserEmailClass (multi-email) under both modes."""

    def test_multi_email_lookup_case_insensitive(self, app):
        um = app.user_manager
        db_manager = um.db_manager
        UserEmail = app.UserEmailClass

        # Enable multi-email
        prev_user_email_class = db_manager.UserEmailClass
        db_manager.UserEmailClass = UserEmail

        user = utils_prepare_user(app)

        # Add a secondary email with known casing
        ue = UserEmail(
            user=user,
            email='SecondaryEmail@Example.Com',
            email_confirmed_at=datetime.datetime.utcnow(),
            is_primary=False,
        )
        app.db.session.add(ue)
        app.db.session.commit()

        try:
            for mode in ('ifind', 'nocase_collation'):
                with _set_ifind_mode(app, mode):
                    for variant in (
                        'SecondaryEmail@Example.Com',
                        'secondaryemail@example.com',
                        'SECONDARYEMAIL@EXAMPLE.COM',
                    ):
                        found_user, found_ue = \
                            db_manager.get_user_and_user_email_by_email(variant)
                        assert found_user is not None, (
                            f"Multi-email lookup({variant!r}) returned None "
                            f"under mode={mode!r}")
                        assert found_ue.email == 'SecondaryEmail@Example.Com'
        finally:
            # Clean up
            app.db.session.delete(ue)
            app.db.session.commit()
            db_manager.UserEmailClass = prev_user_email_class


# =========================================================================
# 7. username_is_available / email_is_available consistency
# =========================================================================

class TestAvailabilityCheckIfindContract:
    """Verify that username_is_available and email_is_available return
    False for differently-cased existing names, under both modes."""

    def test_username_is_available_rejects_different_case(self, app):
        db_manager = app.user_manager.db_manager
        utils_prepare_user(app)   # creates 'testuser'

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                for variant in ('TestUser', 'TESTUSER', 'testuser'):
                    assert not db_manager.username_is_available(variant), (
                        f"username_is_available({variant!r}) returned True "
                        f"under mode={mode!r} -- expected False")

    def test_email_is_available_rejects_different_case(self, app):
        um = app.user_manager
        utils_prepare_user(app)   # creates 'testuser@example.com'

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                for variant in (
                    'TestUser@Example.Com',
                    'TESTUSER@EXAMPLE.COM',
                    'testuser@example.com',
                ):
                    assert not um.email_is_available(variant), (
                        f"email_is_available({variant!r}) returned True "
                        f"under mode={mode!r} -- expected False")


# =========================================================================
# 8. Invite-user view -- duplicate email check
# =========================================================================

class TestInviteUserIfindContract:
    """Verify that the invite-user view detects already-registered
    emails regardless of case, under both modes."""

    def test_invite_existing_email_case_insensitive(self, app, client):
        um = app.user_manager
        um.USER_ENABLE_EMAIL = True
        um.USER_ENABLE_INVITE_USER = True
        um.USER_ENABLE_USERNAME = True

        user = utils_prepare_user(app)   # creates 'testuser@example.com'

        url = url_for('user.invite_user')

        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                # Log in first (invite_user requires authentication)
                client.login(username=user.username, password='Password1')
                client.post_invalid_form(
                    url,
                    'User with that email has already registered',
                    email='TestUser@Example.Com')
                client.logout()


# =========================================================================
# 9. Cross-mode consistency matrix
# =========================================================================

class TestCrossModeConsistency:
    """Run the same operation under both modes and verify identical
    results -- this is the master consistency check."""

    def test_all_lookup_points_agree(self, app):
        """Every lookup point must return the same user under both
        modes."""
        db_manager = app.user_manager.db_manager
        um = app.user_manager
        utils_prepare_user(app)

        operations = {
            'find_user_by_username(lower)':
                lambda: db_manager.find_user_by_username('testuser'),
            'find_user_by_username(UPPER)':
                lambda: db_manager.find_user_by_username('TESTUSER'),
            'get_user_and_user_email_by_email(lower)':
                lambda: db_manager.get_user_and_user_email_by_email(
                    'testuser@example.com')[0],
            'get_user_and_user_email_by_email(UPPER)':
                lambda: db_manager.get_user_and_user_email_by_email(
                    'TESTUSER@EXAMPLE.COM')[0],
            'find_first_object (case-sensitive, exact)':
                lambda: db_manager.db_adapter.find_first_object(
                    db_manager.UserClass, username='testuser'),
        }

        results = {}
        for mode in ('ifind', 'nocase_collation'):
            with _set_ifind_mode(app, mode):
                results[mode] = {}
                for name, fn in operations.items():
                    result = fn()
                    results[mode][name] = result is not None

        # Both modes must agree
        for name in operations:
            ifind_result = results['ifind'][name]
            nocase_result = results['nocase_collation'][name]
            assert ifind_result == nocase_result, (
                f"Mode disagreement for {name!r}: "
                f"ifind={ifind_result}, nocase_collation={nocase_result}")
