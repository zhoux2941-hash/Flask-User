"""Tests for TokenManager data-item encoding/decoding.

These verify that the documented reserved characters -- the ``'|'`` separator and a
leading ``'~'`` integer-indicator -- are escaped transparently, so string items
round-trip losslessly instead of silently corrupting the decoded data.
"""

import pytest

from flask_user.token_manager import TokenManager


class _FakeApp(object):
    """Minimal stand-in so TokenManager can build its Fernet cipher without a full
    Flask application; the token encode/decode layer needs nothing else."""
    config = {'SECRET_KEY': 'unit-test-secret-key-0123456789ab'}  # >= 32 bytes


@pytest.fixture
def token_manager():
    return TokenManager(_FakeApp())


# String values that exercise every reserved character and combination.
RESERVED_STRINGS = [
    'abc',                # plain string, no reserved characters
    '',                   # empty string
    '5|abc',              # contains the separator (e.g. a composite primary key id)
    'a|b|c',              # multiple separators
    '~xyz',               # leading '~' -- would be misread as an integer before escaping
    'mid~dle',            # '~' in the middle
    '~',                  # bare '~' -- previously decoded to the integer 0
    '|',                  # bare separator -- previously split into two empty items
    '\\',                 # a single backslash (the escape character itself)
    'a\\b',               # backslash in the middle
    '\\~weird|stuff',     # backslash + leading-tilde + separator combined
    'password|~hash',     # realistic password-hash fragment carrying both reserved chars
]


@pytest.mark.parametrize('value', RESERVED_STRINGS)
def test_encode_decode_roundtrip(token_manager, value):
    """decode_data_items() is the exact inverse of encode_data_items()."""
    encoded = token_manager.encode_data_items(value)
    decoded = token_manager.decode_data_items(encoded)
    assert decoded == [value]


def test_clean_input_format_is_unchanged(token_manager):
    """Inputs without reserved characters keep the original on-the-wire format,
    so previously issued tokens remain decodable."""
    assert token_manager.encode_data_items('abc', 123, 'xyz') == 'abc|~B7|xyz'
    assert token_manager.decode_data_items('abc|~B7|xyz') == ['abc', 123, 'xyz']


def test_string_starting_with_tilde_stays_a_string(token_manager):
    """A string that merely starts with '~' must not be decoded as an integer."""
    encoded = token_manager.encode_data_items('~123')
    decoded = token_manager.decode_data_items(encoded)
    assert decoded == ['~123']
    assert isinstance(decoded[0], str)


def test_mixed_ints_and_reserved_strings(token_manager):
    """Integers and reserved-character strings interleave without misalignment,
    preserving both order and type."""
    args = (5, '5|abc', '~weird', 'norm', 0, '')
    decoded = token_manager.decode_data_items(token_manager.encode_data_items(*args))
    assert decoded == [5, '5|abc', '~weird', 'norm', 0, '']
    assert isinstance(decoded[0], int)
    assert isinstance(decoded[1], str)
    assert isinstance(decoded[2], str)


def test_generate_verify_roundtrip_with_reserved_chars(token_manager):
    """Full encrypt/sign path round-trips reserved characters (e.g. UserMixin.get_id
    encoding user.id together with a slice of the password hash)."""
    token = token_manager.generate_token(42, 'pw|frag~ment')
    assert token_manager.verify_token(token, 3600) == [42, 'pw|frag~ment']


def test_generate_verify_roundtrip_with_composite_key(token_manager):
    """A composite-primary-key style string id (containing '|') survives the token,
    matching the pattern documented in limitations.rst."""
    token = token_manager.generate_token('7|secret', 'abcd~123')
    assert token_manager.verify_token(token, 3600) == ['7|secret', 'abcd~123']
