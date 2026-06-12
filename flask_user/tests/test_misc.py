import pytest

from flask_user import ConfigError

from .utils import utils_prepare_user

# Make sure that uncovered lines are covered
def test_misc(app):
    um = app.user_manager

    user = utils_prepare_user(app)

    # Generate token with data-item other than int or string
    um.token_manager.generate_token(1.1)

    # Hash password with old API
    um.password_manager.verify_password('password', user)


def test_login_identifier_mode_config_errors(app):
    um = app.user_manager

    # Fixtures are session-scoped; remember the original state to restore at the end
    orig_mode = um.USER_LOGIN_IDENTIFIER_MODE
    orig_enable_username = um.USER_ENABLE_USERNAME
    orig_enable_email = um.USER_ENABLE_EMAIL

    try:
        # An invalid mode string raises a ConfigError
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = True
        um.USER_LOGIN_IDENTIFIER_MODE = 'not_a_valid_mode'
        with pytest.raises(ConfigError, match='USER_LOGIN_IDENTIFIER_MODE'):
            um._check_settings(app)

        # A mode that is inconsistent with the ENABLE flags raises a ConfigError
        um.USER_ENABLE_USERNAME = True
        um.USER_ENABLE_EMAIL = False
        um.USER_LOGIN_IDENTIFIER_MODE = 'email_only'
        with pytest.raises(ConfigError, match='USER_LOGIN_IDENTIFIER_MODE'):
            um._check_settings(app)
    finally:
        um.USER_LOGIN_IDENTIFIER_MODE = orig_mode
        um.USER_ENABLE_USERNAME = orig_enable_username
        um.USER_ENABLE_EMAIL = orig_enable_email