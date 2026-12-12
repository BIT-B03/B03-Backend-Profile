import pytest
from flask import Flask
from itsdangerous import URLSafeSerializer

from app.utils.id_hash import decode_id, encode_id

pytestmark = pytest.mark.unit


def _make_mini_app(secret='unit-test-secret-key-at-least-32-bytes'):
    mini_app = Flask(__name__)
    mini_app.config['SECRET_KEY'] = secret
    return mini_app


@pytest.mark.parametrize('raw_id', [0, 1, 42, 999999])
def test_encode_and_decode_id_round_trip(raw_id):
    mini_app = _make_mini_app()
    with mini_app.app_context():
        encoded = encode_id(raw_id)
        assert isinstance(encoded, str)
        assert encoded != str(raw_id)
        assert decode_id(encoded) == raw_id


@pytest.mark.parametrize('bad_hash', ['', None, 123, 'not-a-valid-token', 'abc.def'])
def test_decode_id_rejects_invalid_or_empty_values(bad_hash):
    mini_app = _make_mini_app()
    with mini_app.app_context():
        with pytest.raises(ValueError, match='Invalid ID hash'):
            decode_id(bad_hash)


def test_decode_id_rejects_tampered_or_wrong_secret_token():
    app_a = _make_mini_app('secret-alpha-0123456789abcdef0123456')
    app_b = _make_mini_app('secret-beta--0123456789abcdef0123456')

    with app_a.app_context():
        token = encode_id(77)

    with app_b.app_context():
        with pytest.raises(ValueError, match='Invalid ID hash'):
            decode_id(token)


def test_decode_id_rejects_non_numeric_signed_payload():
    secret = 'unit-test-secret-key-at-least-32-bytes'
    mini_app = _make_mini_app(secret)
    bad_payload = URLSafeSerializer(secret, salt='id-hash').dumps('not-an-int')

    with mini_app.app_context():
        with pytest.raises(ValueError, match='Invalid ID hash'):
            decode_id(bad_payload)
