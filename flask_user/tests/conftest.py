import os
import pytest

from flask_user.tests.tst_app import app as the_app, init_app
from flask_user.tests.tst_utils import TstClient

@pytest.fixture(scope='session')
def app(request):
    test_config = dict(
        SQLALCHEMY_DATABASE_URI='sqlite:///:memory:',   # In-memory sqlite DB
        TESTING=True,            # Propagate exceptions (don't show 500 error page)
        WTF_CSRF_ENABLED=False,  # Disable CSRF token in Flask-Wtf
        LOGIN_DISABLED=False,    # Enable @register_required while app.testing=True
        MAIL_SUPPRESS_SEND=True, # Suppress the sending of emails
        SERVER_NAME='localhost'  # Enable url_for() without request context
    )

    # Establish an application context before running the tests.
    # NOTE: Context must be pushed BEFORE init_app() for Flask-SQLAlchemy 3.x
    ctx = the_app.app_context()
    ctx.push()

    # Create app with test settings
    init_app(the_app, test_config)

    def teardown():
        ctx.pop()

    request.addfinalizer(teardown)
    return the_app


@pytest.fixture(scope='session')
def db(app, request):
    # Retrieve db_adapter through App
    db_manager = app.user_manager.db_manager

    # Create all tables
    db_manager.create_all_tables()

    # Define a teardown() function to drop all tables at end of test
    def teardown():
        db_manager.drop_all_tables()

    # Register teardown function
    request.addfinalizer(teardown)

    return app.db


@pytest.fixture(scope='function')
def session(db, request):
    """Creates a new database session for a test with transaction rollback.

    Compatible with Flask-SQLAlchemy 3.x (no create_scoped_session).
    """
    connection = db.engine.connect()
    transaction = connection.begin()

    # Flask-SQLAlchemy 3.x: use begin_nested for a savepoint
    # within the outer transaction
    outer_session = db.session
    outer_session.close()
    outer_session.configure(bind=connection)
    outer_session.begin()

    def teardown():
        outer_session.rollback()
        outer_session.close()
        transaction.close()
        connection.close()

    request.addfinalizer(teardown)
    return outer_session

@pytest.fixture(scope='session')
def client(app, db, request):
    return TstClient(app.test_client(), db)

