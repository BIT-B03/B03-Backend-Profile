from itsdangerous import URLSafeSerializer, BadSignature
from flask import current_app


def _get_serializer():
    secret = current_app.config.get('SECRET_KEY')
    return URLSafeSerializer(secret, salt='id-hash')


def encode_id(id_value):
    s = _get_serializer()
    return s.dumps(str(id_value))


def decode_id(hash_str):
    s = _get_serializer()
    try:
        val = s.loads(hash_str)
        return int(val)
    except BadSignature as e:
        raise ValueError('Invalid ID hash') from e
