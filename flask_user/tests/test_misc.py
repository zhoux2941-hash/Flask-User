from .utils import utils_prepare_user

# Make sure that uncovered lines are covered
def test_misc(app):
    um = app.user_manager

    user = utils_prepare_user(app)

    # Generate token with data-item other than int or string
    um.token_manager.generate_token(1.1)

    # Hash password with old API
    um.password_manager.verify_password('password', user)


# A token that decrypts successfully but whose payload does not satisfy the
# encoding protocol must be treated as invalid (return None), not raise.
def test_verify_token_with_malformed_payload(app):
    token_manager = app.user_manager.token_manager

    # Non-string tokens are invalid.
    assert token_manager.verify_token(None) is None

    # A string that is not a real token fails the signature/decryption check.
    assert token_manager.verify_token('not-a-real-token') is None

    # A validly-signed token whose decrypted content has a malformed integer
    # segment ('~' prefix followed by a non-ALPHABET character) used to raise a
    # KeyError; it must now resolve to the invalid-token branch.
    malformed_token = token_manager.encrypt_string('~$.')
    assert token_manager.verify_token(malformed_token) is None

    # An empty integer segment ('~' with no body) is also malformed.
    empty_int_token = token_manager.encrypt_string('abc|~')
    assert token_manager.verify_token(empty_int_token) is None

    # A well-formed token still round-trips unchanged.
    good_token = token_manager.generate_token('abc', 123, 'xyz')
    assert token_manager.verify_token(good_token) == ['abc', 123, 'xyz']