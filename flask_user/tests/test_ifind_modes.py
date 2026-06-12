"""Verify that the USER_IFIND_MODE case-insensitive-lookup contract is honored
consistently across the login / registration-dedup / forgot-password / multi-email
code paths, and that the two modes are kept strictly separate:

- ``USER_IFIND_MODE == 'ifind'`` (default): the *framework* performs the case
  folding, so lookups are case insensitive regardless of the column's collation.
- ``USER_IFIND_MODE == 'nocase_collation'``: the *database* performs the case
  folding, so the framework only does a plain (case sensitive) equality find.
  Case insensitivity then depends entirely on the column's collation.

The test User model (see ``tst_app.py``) deliberately declares ``email`` with
``collation='NOCASE'`` but leaves ``username`` with the default (case sensitive)
collation. That contrast lets us prove the separation: under 'nocase_collation'
the un-collated ``username`` becomes case sensitive while the NOCASE ``email``
stays case insensitive, whereas under 'ifind' *both* are case insensitive.

All assertions go through the same DBManager / UserManager methods that the
login view, the unique_username/unique_email validators and the forgot-password
form rely on, so this exercises every entry point at once.
"""

import pytest


@pytest.fixture
def ifind_mode(app):
    """Temporarily override USER_IFIND_MODE, restoring it afterwards.

    Returns a setter so each test can pick its mode. USER_IFIND_MODE is read
    live by DbAdapterInterface.ifind_first_object(), so toggling the attribute
    is enough to switch behavior.
    """
    user_manager = app.user_manager
    original = user_manager.USER_IFIND_MODE

    def _set(mode):
        user_manager.USER_IFIND_MODE = mode

    yield _set

    user_manager.USER_IFIND_MODE = original


def test_ifind_mode_framework_is_case_insensitive(app, ifind_mode):
    """In 'ifind' mode the framework folds case, so lookups are case insensitive
    even for the un-collated ``username`` column."""
    ifind_mode('ifind')
    db_manager = app.user_manager.db_manager

    # username has NO NOCASE collation, yet the framework (ILIKE) matches any case
    assert db_manager.find_user_by_username('member') is not None
    assert db_manager.find_user_by_username('MEMBER') is not None
    assert db_manager.find_user_by_username('MeMbEr') is not None
    assert db_manager.find_user_by_username('does-not-exist') is None

    # email lookup (login-by-email / forgot-password / multi-email) is case insensitive
    user, _user_email = db_manager.get_user_and_user_email_by_email('MEMBER@EXAMPLE.COM')
    assert user is not None
    user, _user_email = db_manager.get_user_and_user_email_by_email('member@example.com')
    assert user is not None

    # registration de-duplication (unique_email_validator -> email_is_available)
    assert app.user_manager.email_is_available('MEMBER@EXAMPLE.COM') is False
    assert app.user_manager.email_is_available('brand-new@example.com') is True


def test_ifind_mode_nocase_collation_defers_to_db(app, ifind_mode):
    """In 'nocase_collation' mode the framework does a plain equality find, so
    case insensitivity depends solely on the column collation."""
    ifind_mode('nocase_collation')
    db_manager = app.user_manager.db_manager

    # email column HAS collation='NOCASE' -> the database folds case
    user, _user_email = db_manager.get_user_and_user_email_by_email('MEMBER@EXAMPLE.COM')
    assert user is not None
    user, _user_email = db_manager.get_user_and_user_email_by_email('member@example.com')
    assert user is not None
    assert app.user_manager.email_is_available('MEMBER@EXAMPLE.COM') is False

    # username column has NO collation -> plain equality -> case SENSITIVE
    assert db_manager.find_user_by_username('member') is not None      # exact match
    assert db_manager.find_user_by_username('MEMBER') is None          # wrong case, no match
    assert db_manager.find_user_by_username('MeMbEr') is None


def test_unknown_ifind_mode_uses_framework_path(app, ifind_mode):
    """Any value other than 'nocase_collation' falls through to the framework
    (ifind) path, so a typo never silently disables case-insensitive lookup."""
    ifind_mode('something-unrecognized')
    db_manager = app.user_manager.db_manager

    assert db_manager.find_user_by_username('MEMBER') is not None
