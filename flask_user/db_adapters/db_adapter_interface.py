"""This module defines the DbAdapter interface.
"""

# Author: Ling Thio <ling.thio@gmail.com>
# Copyright (c) 2013 Ling Thio

from __future__ import print_function

class DbAdapterInterface(object):
    """ Define the DbAdapter interface to manage objects in various databases.

    This interface supports session-based ODMs (``db.session.add()/commit()``)
    as well as object-based ODMs (``object.save()``).
    """

    def __init__(self, app, db):
        """
        Args:
            app(Flask): The Flask appliation instance.
            db: The object-database mapper instance.
        """
        self.app = app
        self.db = db
        self.user_manager = self.app.user_manager

    def add_object(self, object):
        """ Add a new object to the database.

        | Session-based ODMs would call something like ``db.session.add(object)``.
        | Object-based ODMs would call something like ``object.save()``.
        """
        raise NotImplementedError

    def commit(self):
        """Save all modified session objects to the database.

        | Session-based ODMs would call something like ``db.session.commit()``.
        | Object-based ODMs would do nothing.
        """
        raise NotImplementedError

    def delete_object(self, object):
        """ Delete object from database.
        """
        raise NotImplementedError

    def find_objects(self, ObjectClass, **kwargs):
        """ Retrieve all objects of type ``ObjectClass``,
        matching the specified filters in ``**kwargs`` -- case sensitive.
        """
        raise NotImplementedError

    def find_first_object(self, ObjectClass, **kwargs):
        """ Retrieve the first object of type ``ObjectClass``,
        matching the specified filters in ``**kwargs`` -- case sensitive.
        """
        raise NotImplementedError

    def ifind_first_object(self, ObjectClass, **kwargs):
        """ Retrieve the first object of type ``ObjectClass``,
        matching the specified filters in ``**kwargs`` -- case insensitive.

        This method implements the single case-insensitive-find rule that is
        shared by every DbAdapter. A case insensitive lookup can be satisfied in
        exactly two ways, and Flask-User keeps these two paths strictly separate:

        | - ``USER_IFIND_MODE == 'nocase_collation'``: the database column itself
        |     is configured with a case insensitive collation (e.g.
        |     ``collation='NOCASE'`` in SQLAlchemy), so the *database* performs the
        |     case folding. A plain (case sensitive) ``find_first_object()`` suffices.
        | - ``USER_IFIND_MODE == 'ifind'`` (default): the *framework* performs the
        |     case insensitive lookup, delegated to the backend-specific
        |     :meth:`_ifind_first_object`.

        Because the dispatch lives here, all DbAdapters honor ``USER_IFIND_MODE``
        identically; subclasses only implement the framework-side query.
        """
        # Path 1: the database is responsible for case insensitivity (collation).
        if self.user_manager.USER_IFIND_MODE == 'nocase_collation':
            return self.find_first_object(ObjectClass, **kwargs)

        # Path 2: the framework is responsible for case insensitivity.
        return self._ifind_first_object(ObjectClass, **kwargs)

    def _ifind_first_object(self, ObjectClass, **kwargs):
        """ Backend-specific case insensitive find, used when the framework
        performs the case folding (``USER_IFIND_MODE == 'ifind'``).

        Subclasses must implement this to issue a genuinely case insensitive
        query (e.g. SQL ``ILIKE``, MongoEngine ``__iexact``). It is only ever
        called by :meth:`ifind_first_object` and never directly, so it must not
        re-check ``USER_IFIND_MODE``.
        """
        raise NotImplementedError

    def get_object(self, ObjectClass, id):
        """ Retrieve object of type ``ObjectClass`` by ``id``.

        | Returns object on success.
        | Returns None otherwise.
        """
        raise NotImplementedError

    def save_object(self, object):
        """ Save object to database.

        | Session-based ODMs would do nothing.
        | Object-based ODMs would do something like object.save().
        """
        raise NotImplementedError


    # Database management methods
    # ---------------------------

    def create_all_tables(self):
        """Create database tables for all known database data-models."""
        raise NotImplementedError

    def drop_all_tables(self):
        """Drop all tables.

        .. warning:: ALL DATA WILL BE LOST. Use only for automated testing.
        """
        raise NotImplementedError

