import datetime

from flask import current_app
from flask_login import login_user, logout_user

from flask_user import login_required, roles_accepted, roles_required, allow_unconfirmed_email, confirm_email_required

def test_decorators(app, request):

    # Setup view functions with decorators
    # ------------------------------------
    
    def standard_view():
        return 'view'

    @login_required
    def login_required_view():
        return 'view'

    @roles_accepted('A', 'B')
    def roles_accepted_view():
        return 'view'

    @roles_required('A', 'B')
    def roles_required_view():
        return 'view'

    @allow_unconfirmed_email
    def without_view():
        return 'view'

    @allow_unconfirmed_email
    @login_required
    def login_required_without():
        return 'view'

    @allow_unconfirmed_email
    @roles_accepted('A', 'B')
    def roles_accepted_without():
        return 'view'

    @allow_unconfirmed_email
    @roles_required('A', 'B')
    def roles_required_without():
        return 'view'

    um =  current_app.user_manager
    User = um.db_manager.UserClass

    # Create Mock objects (They will NOT be persisted to DB. We can use dummy IDs here)
    user = um.db_manager.UserClass(id=1, password='abcdefgh', email_confirmed_at=None)
    role_a = um.db_manager.RoleClass(id=1, name='A')
    role_b = um.db_manager.RoleClass(id=2, name='B')

    with current_app.test_request_context():
        # Test decorators with an unauthenticated user
        assert standard_view() == 'view'
        assert login_required_view() != 'view'
        assert roles_accepted_view() != 'view'
        assert roles_required_view() != 'view'
        assert without_view() != 'view'
        assert login_required_without() != 'view'
        assert roles_accepted_without() != 'view'
        assert roles_required_without() != 'view'

        # Test decorators with a logged in user without a confirmed email
        login_user(user)
        assert login_required_view() != 'view'
        assert roles_accepted_view() != 'view'
        assert roles_required_view() != 'view'
        assert without_view() == 'view'
        assert login_required_without() == 'view'

        user.roles = []
        assert roles_accepted_view() != 'view'
        assert roles_required_view() != 'view'
        assert roles_accepted_without() != 'view'
        assert roles_required_without() != 'view'

        user.roles = [role_a]
        assert roles_accepted_view() != 'view'
        assert roles_required_view() != 'view'
        assert roles_accepted_without() == 'view'
        assert roles_required_without() != 'view'

        user.roles = [role_b]
        assert roles_accepted_view() != 'view'
        assert roles_required_view() != 'view'
        assert roles_accepted_without() == 'view'
        assert roles_required_without() != 'view'

        user.roles = [role_a, role_b]
        assert roles_accepted_view() != 'view'
        assert roles_required_view() != 'view'
        assert roles_accepted_without() == 'view'
        assert roles_required_without() == 'view'

        # Test decorators with a logged in user with a confirmed email
        user.email_confirmed_at = datetime.datetime.utcnow()
        assert login_required_view() == 'view'
        assert without_view() == 'view'
        assert login_required_without() == 'view'

        user.roles = []
        assert roles_accepted_view() != 'view'
        assert roles_required_view() != 'view'
        assert roles_accepted_without() != 'view'
        assert roles_required_without() != 'view'

        user.roles = [role_a]
        assert roles_accepted_view() == 'view'
        assert roles_required_view() != 'view'
        assert roles_accepted_without() == 'view'
        assert roles_required_without() != 'view'

        user.roles = [role_b]
        assert roles_accepted_view() == 'view'
        assert roles_required_view() != 'view'
        assert roles_accepted_without() == 'view'
        assert roles_required_without() != 'view'

        user.roles = [role_a, role_b]
        assert roles_accepted_view() == 'view'
        assert roles_required_view() == 'view'
        assert roles_accepted_without() == 'view'
        assert roles_required_without() == 'view'

        logout_user()


def test_decorators_grace_mode(app, request):
    """Test that grace mode redirects unconfirmed users to unconfirmed_email_view."""

    um = current_app.user_manager
    User = um.db_manager.UserClass

    saved = um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL
    try:
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = 'grace'

        def standard_view():
            return 'view'

        @login_required
        def login_required_view():
            return 'view'

        @roles_accepted('A', 'B')
        def roles_accepted_view():
            return 'view'

        @roles_required('A', 'B')
        def roles_required_view():
            return 'view'

        @allow_unconfirmed_email
        def without_view():
            return 'view'

        @allow_unconfirmed_email
        @login_required
        def login_required_without():
            return 'view'

        @confirm_email_required
        def strict_view():
            return 'view'

        user = User(id=1, password='abcdefgh', email_confirmed_at=None)
        role_a = um.db_manager.RoleClass(id=1, name='A')
        role_b = um.db_manager.RoleClass(id=2, name='B')
        user.roles = [role_a, role_b]

        with current_app.test_request_context():
            # Unauthenticated user — everything blocked
            assert standard_view() == 'view'
            assert login_required_view() != 'view'
            assert roles_accepted_view() != 'view'
            assert roles_required_view() != 'view'
            assert without_view() != 'view'
            assert login_required_without() != 'view'
            assert strict_view() != 'view'

            # Logged in but unconfirmed — grace mode kicks in
            login_user(user)
            assert login_required_view() != 'view'       # blocked → unconfirmed_email_view
            assert roles_accepted_view() != 'view'       # blocked
            assert roles_required_view() != 'view'       # blocked
            assert without_view() == 'view'              # @allow_unconfirmed_email → ok
            assert login_required_without() == 'view'    # @allow_unconfirmed_email → ok
            assert strict_view() != 'view'               # @confirm_email_required → blocked

            # Confirm email — everything works
            user.email_confirmed_at = datetime.datetime.utcnow()
            assert login_required_view() == 'view'
            assert roles_accepted_view() == 'view'
            assert roles_required_view() == 'view'
            assert without_view() == 'view'
            assert login_required_without() == 'view'
            assert strict_view() == 'view'

            logout_user()

    finally:
        um.USER_ALLOW_LOGIN_WITHOUT_CONFIRMED_EMAIL = saved
