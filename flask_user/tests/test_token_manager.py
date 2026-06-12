"""Unit tests for TokenManager encode/decode validation.

These tests verify that the encoding layer enforces the documented
constraints at runtime:
  - String data items must not contain the SEPARATOR character ('|').
  - String data items must not start with the INTEGER_PREFIX character ('~').
  - Integer-encoded items with invalid base-64 characters are rejected on decode.

These tests are intentionally isolated from the database / full-app fixtures
so they can run without any ORM setup.
"""

import pytest
from flask import Flask

from flask_user.token_manager import TokenManager


@pytest.fixture()
def tm():
    """Lightweight TokenManager backed by a minimal Flask app."""
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "x" * 32  # exactly 32 bytes — no warning
    with app.app_context():
        return TokenManager(app)


# ---------------------------------------------------------------------------
# encode_data_items — validation
# ---------------------------------------------------------------------------

class TestEncodeDataItems:
    """Validation in encode_data_items (generate_token path)."""

    def test_string_with_separator_is_rejected(self, tm):
        with pytest.raises(ValueError, match="separator"):
            tm.encode_data_items("a|b")

    def test_string_with_separator_in_middle_is_rejected(self, tm):
        with pytest.raises(ValueError, match="separator"):
            tm.encode_data_items("hello|world")

    def test_string_starting_with_integer_prefix_is_rejected(self, tm):
        with pytest.raises(ValueError, match="integer prefix"):
            tm.encode_data_items("~abc")

    def test_string_that_is_only_integer_prefix_is_rejected(self, tm):
        with pytest.raises(ValueError, match="integer prefix"):
            tm.encode_data_items("~")

    def test_non_int_type_with_separator_is_rejected(self, tm):
        """Float fallback path: str() output with '|' must be caught."""
        class PipeStr:
            def __str__(self):
                return "a|b"
        with pytest.raises(ValueError, match="separator"):
            tm.encode_data_items(PipeStr())

    def test_non_int_type_with_tilde_prefix_is_rejected(self, tm):
        class TildeStr:
            def __str__(self):
                return "~abc"
        with pytest.raises(ValueError, match="integer prefix"):
            tm.encode_data_items(TildeStr())

    def test_integer_item_is_not_validated_as_string(self, tm):
        """Integers bypass the string constraint check entirely."""
        # Should not raise — integers are always valid
        result = tm.encode_data_items(0)
        assert result == "~A"


# ---------------------------------------------------------------------------
# decode_data_items — defense-in-depth
# ---------------------------------------------------------------------------

class TestDecodeDataItems:
    """Defense-in-depth validation in decode_data_items (verify_token path)."""

    def test_invalid_base64_under_integer_prefix_is_rejected(self, tm):
        # '~' followed by a character not in ALPHABET (e.g. '!')
        with pytest.raises(ValueError, match="Invalid character"):
            tm.decode_data_items("~!invalid")

    def test_valid_round_trip_passes_through_decode(self, tm):
        encoded = tm.encode_data_items("hello", 42, "world")
        result = tm.decode_data_items(encoded)
        assert result == ["hello", 42, "world"]


# ---------------------------------------------------------------------------
# Round-trip tests
# ---------------------------------------------------------------------------

class TestRoundTrip:
    """Successful encode + decode round-trips for valid data."""

    def test_string_round_trip(self, tm):
        token = tm.generate_token("hello")
        assert tm.verify_token(token, 3600) == ["hello"]

    def test_integer_round_trip(self, tm):
        token = tm.generate_token(42)
        assert tm.verify_token(token, 3600) == [42]

    def test_mixed_round_trip(self, tm):
        token = tm.generate_token("abc", 123, "xyz")
        data = tm.verify_token(token, 3600)
        assert data == ["abc", 123, "xyz"]

    def test_empty_string_round_trip(self, tm):
        token = tm.generate_token("")
        assert tm.verify_token(token, 3600) == [""]

    def test_zero_round_trip(self, tm):
        token = tm.generate_token(0)
        assert tm.verify_token(token, 3600) == [0]

    def test_large_integer_round_trip(self, tm):
        token = tm.generate_token(999999999999)
        assert tm.verify_token(token, 3600) == [999999999999]

    def test_float_fallback_round_trip(self, tm):
        """Non-str, non-int types fall through to str() — valid if result
        doesn't contain reserved characters."""
        token = tm.generate_token(1.1)
        # str(1.1) == '1.1', which is a valid string item
        assert tm.verify_token(token, 3600) == ["1.1"]

    def test_password_tail_round_trip(self, tm):
        """Simulate the UserMixin.get_id() use case: last 8 chars of a hash."""
        password_tail = "a3f1b2c9"  # typical hex hash suffix
        token = tm.generate_token(7, password_tail)
        data = tm.verify_token(token, 3600)
        assert data == [7, "a3f1b2c9"]


# ---------------------------------------------------------------------------
# verify_token resilience
# ---------------------------------------------------------------------------

class TestVerifyTokenResilience:
    """verify_token should return None (not raise) for any malformed input."""

    def test_garbage_token_returns_none(self, tm):
        assert tm.verify_token("not-a-real-token", 3600) is None

    def test_empty_string_token_returns_none(self, tm):
        assert tm.verify_token("", 3600) is None
