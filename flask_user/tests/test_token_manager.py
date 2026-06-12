"""Tests for the TokenManager purpose/version protocol and legacy-token compatibility."""

import pytest


def test_generate_and_verify_with_purpose(app):
    tm = app.user_manager.token_manager

    token = tm.generate_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, 42, 'abc')
    data_items = tm.verify_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, token, 3600)

    # The header and purpose items are stripped; only the caller's data remains.
    assert data_items == [42, 'abc']


def test_versioned_token_embeds_header_and_purpose(app):
    tm = app.user_manager.token_manager

    token = tm.generate_token_with_purpose(tm.PURPOSE_RESET_PASSWORD, 7)

    # The general verify_token() exposes the full payload, including the protocol
    # header and the purpose, ahead of the caller's data items.
    raw_items = tm.verify_token(token, 3600)
    assert raw_items[0] == tm.TOKEN_HEADER_PREFIX + str(tm.CURRENT_TOKEN_VERSION)
    assert raw_items[1] == tm.PURPOSE_RESET_PASSWORD
    assert raw_items[2] == 7


def test_purpose_mismatch_is_rejected(app):
    tm = app.user_manager.token_manager

    token = tm.generate_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, 1)

    # A token issued for one purpose must not verify against another purpose.
    assert tm.verify_token_with_purpose(tm.PURPOSE_RESET_PASSWORD, token, 3600) is None
    # ... but it still verifies against its own purpose.
    assert tm.verify_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, token, 3600) == [1]


def test_unsupported_version_is_rejected(app):
    tm = app.user_manager.token_manager

    # Craft a token that carries a version header for an unsupported version.
    bogus_version = max(tm.SUPPORTED_TOKEN_VERSIONS) + 999
    header = tm.TOKEN_HEADER_PREFIX + str(bogus_version)
    token = tm.generate_token(header, tm.PURPOSE_CONFIRM_EMAIL, 1)

    assert tm.verify_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, token, 3600) is None


def test_legacy_token_accept_and_reject(app):
    tm = app.user_manager.token_manager

    # A legacy token carries no purpose/version header (just the raw data items).
    legacy_token = tm.generate_token(5)

    # Accepted (and returned as-is) when accept_legacy_tokens is True.
    assert tm.verify_token_with_purpose(
        tm.PURPOSE_CONFIRM_EMAIL, legacy_token, 3600, accept_legacy_tokens=True) == [5]
    # Rejected when accept_legacy_tokens is False.
    assert tm.verify_token_with_purpose(
        tm.PURPOSE_CONFIRM_EMAIL, legacy_token, 3600, accept_legacy_tokens=False) is None


def test_wrapper_honors_setting(app):
    um = app.user_manager
    tm = um.token_manager

    # The UserManager wrapper round-trips a purpose token.
    token = um.generate_token_with_purpose(tm.PURPOSE_INVITE_USER, 3)
    assert um.verify_token_with_purpose(tm.PURPOSE_INVITE_USER, token, 3600) == [3]

    # The wrapper honors the USER_TOKEN_ACCEPT_LEGACY_TOKENS setting for legacy tokens.
    legacy_token = tm.generate_token(9)
    saved = um.USER_TOKEN_ACCEPT_LEGACY_TOKENS
    try:
        um.USER_TOKEN_ACCEPT_LEGACY_TOKENS = True
        assert um.verify_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, legacy_token, 3600) == [9]

        um.USER_TOKEN_ACCEPT_LEGACY_TOKENS = False
        assert um.verify_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, legacy_token, 3600) is None
    finally:
        um.USER_TOKEN_ACCEPT_LEGACY_TOKENS = saved


def test_invalid_token_returns_none(app):
    tm = app.user_manager.token_manager
    assert tm.verify_token_with_purpose(tm.PURPOSE_CONFIRM_EMAIL, 'INVALID_TOKEN', 3600) is None


def test_invalid_purpose_is_rejected(app):
    tm = app.user_manager.token_manager

    # Empty purpose
    with pytest.raises(ValueError):
        tm.generate_token_with_purpose('', 1)
    # Purpose containing the data-item separator
    with pytest.raises(ValueError):
        tm.generate_token_with_purpose('a' + tm.SEPARATOR + 'b', 1)
    # Purpose starting with the integer prefix
    with pytest.raises(ValueError):
        tm.generate_token_with_purpose(tm.INTEGER_PREFIX + 'bad', 1)
    # Purpose starting with the version-header prefix
    with pytest.raises(ValueError):
        tm.generate_token_with_purpose(tm.TOKEN_HEADER_PREFIX + 'bad', 1)
