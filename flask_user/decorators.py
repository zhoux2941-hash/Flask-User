""" This module defines Flask-User decorators
such as @login_required, @roles_accepted and @roles_required and @confirmed_email_required.
"""

# Author: Ling Thio <ling.thio@gmail.com>
# Copyright (c) 2013 Ling Thio

from functools import wraps
from flask import current_app, g
from flask_login import current_user


def _is_authenticated(user_manager):
    """Returns True if the current user is logged in."""
    return user_manager.call_or_get(current_user.is_authenticated)


def _confirmed_email_required_for_request(user_manager):
    """Returns True if a confirmed email address is required to access a
    ``@login_required`` / ``@roles_*`` view for the current request.

    A confirmed email address is NOT required when:

    - the view is decorated with ``@allow_unconfirmed_email``
      (``g._flask_user_allow_unconfirmed_email`` is set), or
    - the application runs in 'grace' mode
      (``USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL == 'grace'``), which lets
      logged-in users without a confirmed email address browse normal
      protected views.
    """
    if getattr(g, '_flask_user_allow_unconfirmed_email', False):
        return False
    if user_manager.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL == 'grace':
        return False
    return True


def _check_access(user_manager, require_confirmed_email, guide_to_confirm=False):
    """Verifies that the current user may access a protected view.

    | Returns a redirect response when access is denied.
    | Returns None when access is allowed.

    | Not logged in: returns unauthenticated_view().
    | Logged in but missing a required confirmed email address: returns
        unconfirmed_email_view() when ``guide_to_confirm`` is True,
        else unauthenticated_view().
    """
    # User must be logged in
    if not _is_authenticated(user_manager):
        return user_manager.unauthenticated_view()

    # User must have a confirmed email address (when required for this view)
    if require_confirmed_email \
            and not user_manager.db_manager.user_has_confirmed_email(current_user):
        if guide_to_confirm:
            return user_manager.unconfirmed_email_view()
        return user_manager.unauthenticated_view()

    # Access is allowed
    return None


def _is_logged_in_with_confirmed_email(user_manager):
    """| Returns True if the user is logged in and either has a confirmed email
        address or is allowed to proceed without one.
    | Returns False otherwise.
    """
    return _check_access(
        user_manager, _confirmed_email_required_for_request(user_manager)) is None


def login_required(view_function):
    """ This decorator ensures that the current user is logged in.

    Example::

        @route('/member_page')
        @login_required
        def member_page():  # User must be logged in
            ...

    If USER_ENABLE_EMAIL is True and USER_ENABLE_CONFIRM_EMAIL is True,
    this view decorator also ensures that the user has a confirmed email address.

    | Calls unauthorized_view() when the user is not logged in
        or when the user has not confirmed their email address.
    | Calls the decorated view otherwise.
    """
    @wraps(view_function)    # Tells debuggers that is is a function wrapper
    def decorator(*args, **kwargs):
        user_manager = current_app.user_manager

        # User must be logged in (with a confirmed email address, unless this
        # view or 'grace' mode allows unconfirmed email addresses)
        denied = _check_access(
            user_manager, _confirmed_email_required_for_request(user_manager))
        if denied is not None:
            return denied

        # It's OK to call the view
        return view_function(*args, **kwargs)

    return decorator


def confirmed_email_required(view_function):
    """ This decorator ensures that the current user is logged in **and**
    has a confirmed email address.

    Unlike ``@login_required``, this decorator always requires a confirmed
    email address, even when ``USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL`` is
    set to ``True`` or ``'grace'``. Use it to protect sensitive views (such as
    changing a password) that must not be accessed by users who have not yet
    confirmed their email address.

    Example::

        @route('/change-password')
        @confirmed_email_required
        def change_password():  # User must be logged in with a confirmed email
            ...

    | Calls unauthenticated_view() when the user is not logged in.
    | Calls unconfirmed_email_view() when the user has not confirmed their
        email address.
    | Calls the decorated view otherwise.
    """
    @wraps(view_function)    # Tells debuggers that is is a function wrapper
    def decorator(*args, **kwargs):
        user_manager = current_app.user_manager

        # User must be logged in AND have a confirmed email address,
        # regardless of the USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL setting
        denied = _check_access(
            user_manager, require_confirmed_email=True, guide_to_confirm=True)
        if denied is not None:
            return denied

        # It's OK to call the view
        return view_function(*args, **kwargs)

    return decorator


def roles_accepted(*role_names):
    """| This decorator ensures that the current user is logged in,
    | and has *at least one* of the specified roles (OR operation).

    Example::

        @route('/edit_article')
        @roles_accepted('Writer', 'Editor')
        def edit_article():  # User must be 'Writer' OR 'Editor'
            ...

    | Calls unauthenticated_view() when the user is not logged in
        or when user has not confirmed their email address.
    | Calls unauthorized_view() when the user does not have the required roles.
    | Calls the decorated view otherwise.
    """
    # convert the list to a list containing that list.
    # Because roles_required(a, b) requires A AND B
    # while roles_required([a, b]) requires A OR B
    def wrapper(view_function):

        @wraps(view_function)    # Tells debuggers that is is a function wrapper
        def decorator(*args, **kwargs):
            user_manager = current_app.user_manager

            # User must be logged in with a confirmed email address
            denied = _check_access(
                user_manager, _confirmed_email_required_for_request(user_manager))
            if denied is not None:
                return denied

            # User must have the required roles
            # NB: roles_required would call has_roles(*role_names): ('A', 'B') --> ('A', 'B')
            # But: roles_accepted must call has_roles(role_names):  ('A', 'B') --< (('A', 'B'),)
            if not current_user.has_roles(role_names):
                # Redirect to the unauthorized page
                return user_manager.unauthorized_view()

            # It's OK to call the view
            return view_function(*args, **kwargs)

        return decorator

    return wrapper


def roles_required(*role_names):
    """| This decorator ensures that the current user is logged in,
    | and has *all* of the specified roles (AND operation).

    Example::

        @route('/escape')
        @roles_required('Special', 'Agent')
        def escape_capture():  # User must be 'Special' AND 'Agent'
            ...

    | Calls unauthenticated_view() when the user is not logged in
        or when user has not confirmed their email address.
    | Calls unauthorized_view() when the user does not have the required roles.
    | Calls the decorated view otherwise.
    """
    def wrapper(view_function):

        @wraps(view_function)    # Tells debuggers that is is a function wrapper
        def decorator(*args, **kwargs):
            user_manager = current_app.user_manager

            # User must be logged in with a confirmed email address
            denied = _check_access(
                user_manager, _confirmed_email_required_for_request(user_manager))
            if denied is not None:
                return denied

            # User must have the required roles
            if not current_user.has_roles(*role_names):
                # Redirect to the unauthorized page
                return user_manager.unauthorized_view()

            # It's OK to call the view
            return view_function(*args, **kwargs)

        return decorator

    return wrapper



def allow_unconfirmed_email(view_function):
    """ This decorator ensures that the user is logged in,
    but allows users with or without a confirmed email addresses
    to access this particular view.

    It works in tandem with the ``USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL=True`` setting.

    .. caution::

        | Use ``USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL=True`` and
            ``@allow_unconfirmed_email`` with caution,
            as they relax security requirements.
        | Make sure that decorated views **never call other views directly**.
            Allways use ``redirect()`` to ensure proper view protection.


    Example::

        @route('/show_promotion')
        @allow_unconfirmed_emails
        def show_promotion():   # Logged in, with or without
            ...                 # confirmed email address

    It can also precede the ``@roles_required`` and ``@roles_accepted`` view decorators::

        @route('/show_promotion')
        @allow_unconfirmed_emails
        @roles_required('Visitor')
        def show_promotion():   # Logged in, with or without
            ...                 # confirmed email address

    | Calls unauthorized_view() when the user is not logged in.
    | Calls the decorated view otherwise.
    """
    @wraps(view_function)    # Tells debuggers that is is a function wrapper
    def decorator(*args, **kwargs):
        # Sets a boolean on the global request context
        g._flask_user_allow_unconfirmed_email = True

        # Catch exceptions to properly unset boolean on exceptions
        try:
            user_manager = current_app.user_manager

            # User must be logged in (a confirmed email address is not required
            # because g._flask_user_allow_unconfirmed_email is set above)
            denied = _check_access(
                user_manager, _confirmed_email_required_for_request(user_manager))
            if denied is not None:
                return denied

            # It's OK to call the view
            return view_function(*args, **kwargs)

        finally:
            # Allways unset the boolean, whether exceptions occurred or not
            g._flask_user_allow_unconfirmed_email = False

    return decorator
