"""Regression tests for the remember-me / session-restoration token chain.

A remember-me cookie left in the browser after the matching account was deleted
(or the database was cleared) used to crash the whole request with a 500:
UserMixin.get_user_by_token() loaded a None user and then dereferenced
``user.password[-8:]``. A stale cookie must instead resolve to 'logged-out'.
"""


def _create_user(app, username, email):
    """Create and commit a throwaway user; return it."""
    um = app.user_manager
    db_manager = um.db_manager
    user = db_manager.add_user(
        username=username,
        email=email,
        password=um.hash_password('Password1'),
    )
    db_manager.commit()
    return user


def test_get_user_by_token_returns_user_for_valid_token(app, db):
    um = app.user_manager
    User = um.db_manager.UserClass

    user = _create_user(app, 'tokenuser_valid', 'tokenuser_valid@example.com')
    try:
        token = user.get_id()

        loaded = User.get_user_by_token(token)
        assert loaded is not None
        assert loaded.id == user.id
    finally:
        um.db_manager.delete_object(user)
        um.db_manager.commit()


def test_get_user_by_token_rejects_password_suffix_mismatch(app, db):
    # A token whose password suffix no longer matches (e.g. after a password
    # change) must be rejected -- returning None, not raising.
    um = app.user_manager
    User = um.db_manager.UserClass

    user = _create_user(app, 'tokenuser_pw', 'tokenuser_pw@example.com')
    try:
        token = um.generate_token(user.id, 'badsuffx')  # wrong password suffix
        assert User.get_user_by_token(token) is None
    finally:
        um.db_manager.delete_object(user)
        um.db_manager.commit()


def test_get_user_by_token_rejects_invalid_token(app, db):
    # A garbage / tampered token must decode to nothing and return None.
    um = app.user_manager
    User = um.db_manager.UserClass
    assert User.get_user_by_token('this-is-not-a-valid-token') is None


def test_get_user_by_token_for_deleted_user_returns_none(app, db):
    # THE regression: a validly-signed remember-me token whose user has since
    # been deleted must resolve to None instead of crashing on user.password.
    um = app.user_manager
    User = um.db_manager.UserClass

    user = _create_user(app, 'tokenuser_gone', 'tokenuser_gone@example.com')
    token = user.get_id()

    # Simulate "account deleted" / "database cleared" while the cookie lives on.
    um.db_manager.delete_object(user)
    um.db_manager.commit()

    # Must NOT raise; a stale cookie is at most 'logged-out'.
    assert User.get_user_by_token(token) is None


def test_user_loader_for_deleted_user_returns_none(app, db):
    # The Flask-Login user_loader is the actual session-restoration entry point.
    # It must also resolve a deleted-user token to None (anonymous request)
    # rather than letting the exception bubble up into a 500.
    um = app.user_manager

    user = _create_user(app, 'tokenuser_loader', 'tokenuser_loader@example.com')
    token = user.get_id()

    um.db_manager.delete_object(user)
    um.db_manager.commit()

    user_loader = getattr(um.login_manager, '_user_callback', None)
    assert user_loader is not None, 'Flask-Login user_loader is not registered'
    assert user_loader(token) is None
