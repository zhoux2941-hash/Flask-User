import types

import pytest

from flask_user.db_adapters import MongoDbAdapter, PynamoDbAdapter
from flask_user.db_manager import DBManager


def test_mongoengine_db_adapter(app):
    # Make sure Flask-MongoEngine and MongoEngine are installed
    try:
        from flask_mongoengine import MongoEngine
        from mongoengine import connect
    except ImportError:
        return

    # Import ConnectionError or MongoEngineConnectionError, depending on version
    try:
        from mongoengine.connection import MongoEngineConnectionError   # 0.11.0+
    except ImportError:
        from mongoengine.connection import ConnectionError as MongoEngineConnectionError   # 0.10.9 and down

    # Make sure that a MongoDB server is up and running on localhost:27017
    try:
        db = MongoEngine(app)
    except MongoEngineConnectionError:
        return

    class User(db.Document):
        username = db.StringField(default='')
        roles = db.ListField(db.StringField(), default=[])

    db_manager = DBManager(app, db, UserClass=User)

    username = 'username'

    # Test create_all_tables
    db_manager.drop_all_tables()
    db_manager.create_all_tables()

    # Test add_object
    user1 = db_manager.add_user(username='username')
    user2 = db_manager.add_user(username='SecondUser')
    db_manager.commit()

    # Test tokenizing MongoDB IDs
    token_manager = app.user_manager.token_manager
    token = token_manager.generate_token(user1.id)
    assert(token_manager.verify_token(token, 3600))

    # Test get_object
    user = db_manager.get_user_by_id('1234567890ab1234567890ab')
    assert user==None
    user = db_manager.get_user_by_id(user1.id)
    assert user==user1

    # Test find methods
    user = db_manager.find_user_by_username('Xyz')
    assert user==None
    user = db_manager.find_user_by_username(username)
    assert user==user1

    # Test find_objects, directly through adapter
    users = db_manager.db_adapter.find_objects(User)

    # Test save_object
    user.username='NewUsername'
    db_manager.save_object(user)
    db_manager.commit()
    user = db_manager.get_user_by_id(user.id)
    assert user==user1
    assert user.username=='NewUsername'

    # Test user_role methods
    db_manager.add_user_role(user1, 'Admin')
    db_manager.add_user_role(user1, 'Agent')
    user_roles = db_manager.get_user_roles(user1)
    assert user_roles == ['Admin', 'Agent']

    # Test delete_object
    user1_id = user1.id
    db_manager.delete_object(user1)
    db_manager.commit()
    user = db_manager.get_user_by_id(user1_id)
    assert user==None
    user = db_manager.get_user_by_id(user2.id)
    assert user==user2

    # Test drop_all_tables
    db_manager.drop_all_tables()
    user = db_manager.get_user_by_id(user2.id)
    assert user==None


# -----------------------------------------------------------------------------
# PynamoDbAdapter contract tests
#
# These verify that PynamoDbAdapter honors the same "not found" contract as the
# other adapters: find_first_object()/ifind_first_object() return None on a miss
# (never raise), and ifind_first_object() matches case-insensitively.
#
# PynamoDbAdapter.find_first_object() has no hard dependency on the (optional)
# pynamodb package, so those tests run everywhere. The ifind test needs
# pynamodb's UnicodeAttribute and is skipped when pynamodb is not installed.
# -----------------------------------------------------------------------------

class _FakeUserManager(object):
    def __init__(self, ifind_mode='ifind'):
        self.USER_IFIND_MODE = ifind_mode


def _make_pynamo_adapter(ifind_mode='ifind'):
    # PynamoDbAdapter only reads user_manager.USER_IFIND_MODE, so a stand-in app
    # exposing a user_manager is enough to construct it without a Flask app.
    fake_app = types.SimpleNamespace(user_manager=_FakeUserManager(ifind_mode))
    return PynamoDbAdapter(fake_app)


class _Condition(object):
    """Stand-in for a pynamodb filter condition; supports the & combinator."""
    def __and__(self, other):
        return self


class _Attribute(object):
    """Stand-in for a pynamodb attribute; ``attr == value`` yields a condition."""
    def __eq__(self, other):
        return _Condition()


def _fake_model(scan_results, attribute_factory=_Attribute):
    """Build a stand-in ObjectClass whose scan() returns ``scan_results``."""

    class _FakeModel(object):
        username = attribute_factory()
        email = attribute_factory()

        @classmethod
        def scan(cls, filter=None, limit=None):
            return list(scan_results)

    return _FakeModel


def test_pynamo_find_first_object_returns_none_when_not_found():
    adapter = _make_pynamo_adapter()
    ObjectClass = _fake_model([])
    # A miss must return None, not raise IndexError.
    assert adapter.find_first_object(ObjectClass, username='nobody') is None


def test_pynamo_find_first_object_returns_object_when_found():
    adapter = _make_pynamo_adapter()
    found = types.SimpleNamespace(username='alice')
    ObjectClass = _fake_model([found])
    assert adapter.find_first_object(ObjectClass, username='alice') is found


def test_pynamo_ifind_first_object_is_case_insensitive_and_none_safe():
    pytest.importorskip('pynamodb.attributes')
    from pynamodb.attributes import UnicodeAttribute

    adapter = _make_pynamo_adapter(ifind_mode='ifind')

    stored = types.SimpleNamespace(username='Alice', email='Alice@Example.com')
    # A record whose attribute is None must not crash the comparison.
    none_record = types.SimpleNamespace(username='bob', email=None)
    ObjectClass = _fake_model([none_record, stored], attribute_factory=UnicodeAttribute)

    # Query with different case still matches (both sides are lowercased).
    assert adapter.ifind_first_object(ObjectClass, email='ALICE@EXAMPLE.com') is stored

    # A miss returns None, never raises.
    ObjectClass = _fake_model([stored], attribute_factory=UnicodeAttribute)
    assert adapter.ifind_first_object(ObjectClass, email='ghost@example.com') is None




