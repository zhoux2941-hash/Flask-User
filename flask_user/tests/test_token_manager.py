"""Dedicated tests for the TokenManager purpose/version protocol.

These tests exercise:
- New-format token generation and verification with purpose/version headers
- Legacy (pre-1.0.3) token backward compatibility
- Purpose mismatch rejection
- Version validation
- Config-driven legacy token policy (USER_ALLOW_LEGACY_TOKENS)
- Low-level encode/decode helpers
- Session token round-trip
"""

import time
import pytest

from flask_user.token_manager import TokenManager


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_legacy_token(tm, *args):
    """Generate a token in the old format (no purpose/version header)."""
    return tm.generate_token(*args)  # purpose=None → legacy


def _make_purpose_token(tm, purpose, *args):
    """Generate a token in the new format with purpose/version."""
    return tm.generate_token(*args, purpose=purpose)


# ---------------------------------------------------------------------------
# New-format round-trip
# ---------------------------------------------------------------------------

class TestPurposeRoundTrip:
    """Generate a token with a purpose and verify it back."""

    @pytest.mark.parametrize('purpose,payload', [
        ('confirm_email', (42,)),
        ('reset_password', (99,)),
        ('invite_user', (7,)),
        ('session', (123, 'abcdefgh')),
    ])
    def test_generate_verify_with_purpose(self, app, purpose, payload):
        tm = app.user_manager.token_manager

        token = _make_purpose_token(tm, purpose, *payload)
        result = tm.verify_token(token, 3600, expected_purpose=purpose)

        assert result is not None
        assert list(result) == list(payload)

    def test_session_token_roundtrip(self, app):
        """Session tokens carry user_id + password suffix."""
        tm = app.user_manager.token_manager
        user_id = 55
        pwd_suffix = 'deadbeef'

        token = tm.generate_token(user_id, pwd_suffix, purpose='session')
        result = tm.verify_token(token, 3600, expected_purpose='session')

        assert result is not None
        assert result[0] == user_id
        assert result[1] == pwd_suffix


# ---------------------------------------------------------------------------
# Purpose mismatch
# ---------------------------------------------------------------------------

class TestPurposeMismatch:
    """A token generated for one purpose must not verify for another."""

    def test_confirm_rejected_as_reset(self, app):
        tm = app.user_manager.token_manager
        token = _make_purpose_token(tm, 'confirm_email', 42)

        result = tm.verify_token(token, 3600, expected_purpose='reset_password')
        assert result is None

    def test_reset_rejected_as_invite(self, app):
        tm = app.user_manager.token_manager
        token = _make_purpose_token(tm, 'reset_password', 99)

        result = tm.verify_token(token, 3600, expected_purpose='invite_user')
        assert result is None

    def test_session_rejected_as_confirm(self, app):
        tm = app.user_manager.token_manager
        token = _make_purpose_token(tm, 'session', 1, 'pwd')

        result = tm.verify_token(token, 3600, expected_purpose='confirm_email')
        assert result is None


# ---------------------------------------------------------------------------
# Invalid purpose
# ---------------------------------------------------------------------------

class TestInvalidPurpose:
    """generate_token must reject unknown purpose strings."""

    def test_unknown_purpose_raises(self, app):
        tm = app.user_manager.token_manager
        with pytest.raises(ValueError, match='Invalid token purpose'):
            tm.generate_token(42, purpose='bogus')

    def test_empty_string_purpose_raises(self, app):
        tm = app.user_manager.token_manager
        with pytest.raises(ValueError):
            tm.generate_token(42, purpose='')


# ---------------------------------------------------------------------------
# Legacy token backward compatibility
# ---------------------------------------------------------------------------

class TestLegacyCompat:
    """Tokens generated without a purpose (old format) should still work
    when verified without expected_purpose."""

    def test_legacy_token_still_works(self, app):
        tm = app.user_manager.token_manager

        token = _make_legacy_token(tm, 'abc', 123, 'xyz')
        result = tm.verify_token(token, 3600)

        assert result is not None
        assert result[0] == 'abc'
        assert result[1] == 123
        assert result[2] == 'xyz'

    def test_legacy_token_single_int(self, app):
        tm = app.user_manager.token_manager

        token = _make_legacy_token(tm, 42)
        result = tm.verify_token(token, 3600)

        assert result is not None
        assert result[0] == 42

    def test_legacy_token_rejected_with_expected_purpose(self, app):
        """If the caller expects a purpose, legacy tokens must be rejected."""
        tm = app.user_manager.token_manager

        token = _make_legacy_token(tm, 42)
        result = tm.verify_token(token, 3600, expected_purpose='confirm_email')
        assert result is None

    def test_legacy_token_rejected_by_config(self, app):
        """USER_ALLOW_LEGACY_TOKENS=False should reject old-format tokens."""
        tm = app.user_manager.token_manager

        token = _make_legacy_token(tm, 'abc', 123)

        # Temporarily flip the config
        old_val = app.config.get('USER_ALLOW_LEGACY_TOKENS', True)
        try:
            app.config['USER_ALLOW_LEGACY_TOKENS'] = False
            result = tm.verify_token(token, 3600)
            assert result is None
        finally:
            app.config['USER_ALLOW_LEGACY_TOKENS'] = old_val

    def test_no_purpose_generates_legacy_format(self, app):
        """purpose=None should produce a token decodable as the old format."""
        tm = app.user_manager.token_manager

        token = tm.generate_token(10, 20)  # no purpose

        # Decrypt raw and check there's no purpose header
        raw = tm._decrypt_and_decode(token, 3600)
        assert raw is not None
        # First item should be the original data, not a purpose string
        assert raw[0] == 10
        assert raw[1] == 20


# ---------------------------------------------------------------------------
# Version validation
# ---------------------------------------------------------------------------

class TestTokenVersion:
    """CURRENT_TOKEN_VERSION must be embedded and checked."""

    def test_current_version_embedded(self, app):
        tm = app.user_manager.token_manager
        assert tm.CURRENT_TOKEN_VERSION == 1

        token = _make_purpose_token(tm, 'confirm_email', 42)
        raw = tm._decrypt_and_decode(token, 3600)

        # raw[0] = purpose, raw[1] = version
        assert raw[0] == 'confirm_email'
        assert raw[1] == tm.CURRENT_TOKEN_VERSION

    def test_future_version_rejected(self, app):
        """A token with an unknown version number must be rejected."""
        tm = app.user_manager.token_manager

        # Manually craft a token with version 99
        concat = tm.encode_data_items('confirm_email', 99, 42)
        token = tm.encrypt_string(concat)

        result = tm.verify_token(token, 3600, expected_purpose='confirm_email')
        assert result is None

        # Also rejected without expected_purpose (unknown version)
        result2 = tm.verify_token(token, 3600)
        assert result2 is None


# ---------------------------------------------------------------------------
# Expiration & invalid tokens
# ---------------------------------------------------------------------------

class TestExpirationAndInvalid:
    def test_expired_token(self, app):
        tm = app.user_manager.token_manager

        token = _make_purpose_token(tm, 'session', 1, 'pwd')

        # Use a negative expiration to force expiry
        result = tm.verify_token(token, -1, expected_purpose='session')
        assert result is None

    def test_invalid_token_string(self, app):
        tm = app.user_manager.token_manager

        result = tm.verify_token('this-is-not-a-valid-token', 3600)
        assert result is None

    def test_empty_token(self, app):
        tm = app.user_manager.token_manager

        result = tm.verify_token('', 3600)
        assert result is None


# ---------------------------------------------------------------------------
# Low-level encode/decode helpers
# ---------------------------------------------------------------------------

class TestEncodeDecode:
    def test_encode_decode_int(self, app):
        tm = app.user_manager.token_manager

        for n in [0, 1, 63, 64, 123, 1000, 999999]:
            encoded = tm.encode_int(n)
            decoded = tm.decode_int(encoded)
            assert decoded == n

    def test_encode_decode_data_items_strings(self, app):
        tm = app.user_manager.token_manager

        encoded = tm.encode_data_items('hello', 'world')
        decoded = tm.decode_data_items(encoded)
        assert decoded == ['hello', 'world']

    def test_encode_decode_data_items_integers(self, app):
        tm = app.user_manager.token_manager

        encoded = tm.encode_data_items(42, 100)
        decoded = tm.decode_data_items(encoded)
        assert decoded == [42, 100]

    def test_encode_decode_data_items_mixed(self, app):
        tm = app.user_manager.token_manager

        encoded = tm.encode_data_items('abc', 123, 'xyz')
        assert encoded == 'abc|~B7|xyz'
        decoded = tm.decode_data_items(encoded)
        assert decoded == ['abc', 123, 'xyz']

    def test_encode_decode_data_items_with_purpose(self, app):
        tm = app.user_manager.token_manager

        encoded = tm.encode_data_items('session', 1, 42, 'pwd')
        decoded = tm.decode_data_items(encoded)
        assert decoded == ['session', 1, 42, 'pwd']

    def test_encode_data_items_other_types(self, app):
        tm = app.user_manager.token_manager

        # Floats get str()-converted
        encoded = tm.encode_data_items(1.1)
        decoded = tm.decode_data_items(encoded)
        assert decoded == ['1.1']


# ---------------------------------------------------------------------------
# Verify without expected_purpose returns raw items for new-format tokens
# ---------------------------------------------------------------------------

class TestVerifyWithoutPurpose:
    def test_new_token_without_expected_purpose_strips_header(self, app):
        """Without expected_purpose, new-format tokens still get header-stripped."""
        tm = app.user_manager.token_manager

        token = _make_purpose_token(tm, 'confirm_email', 42)
        result = tm.verify_token(token, 3600)  # no expected_purpose

        # The heuristic recognises new format and returns payload only.
        assert result is not None
        assert result == [42]

    def test_legacy_token_with_purpose_like_first_item(self, app):
        """Edge case: a legacy token whose first data item happens to match
        a valid purpose name but the 'version' field doesn't match
        CURRENT_TOKEN_VERSION → rejected as unknown version."""
        tm = app.user_manager.token_manager

        # generate_token('session', 42) without purpose kwarg → legacy format
        # Encoded as: "session|~1s" → decoded as ['session', 42]
        # Heuristic sees: purpose='session', version=42 → 42 != 1 → None
        token = tm.generate_token('session', 42)  # legacy, no purpose kwarg
        result = tm.verify_token(token, 3600)
        assert result is None  # version mismatch → rejected
