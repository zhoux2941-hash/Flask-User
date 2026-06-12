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

    # Flask-SQLAlchemy 3.x requires an active app context for the
    # drop_all/create_all calls that init_app() performs, so run init_app()
    # inside a temporary application context.
    with the_app.app_context():
        init_app(the_app, test_config)

    # Establish the long-lived application context for the tests. It is created
    # after init_app() has configured SERVER_NAME and registered the routes, so
    # the context's URL adapter can build URLs with url_for() outside a request.
    ctx = the_app.app_context()
    ctx.push()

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
    """Creates a new database session for a test."""
    connection = db.engine.connect()
    transaction = connection.begin()

    options = dict(bind=connection, binds={})
    session = db.create_scoped_session(options=options)

    db.session = session

    def teardown():
        transaction.rollback()
        connection.close()
        session.remove()

    request.addfinalizer(teardown)
    return session

@pytest.fixture(scope='session')
def client(app, db, request):
    return TstClient(app.test_client(), db)

