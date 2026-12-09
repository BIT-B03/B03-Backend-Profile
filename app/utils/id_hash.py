from flask import current_app
from itsdangerous import BadSignature, URLSafeSerializer


def _get_serializer() -> URLSafeSerializer:
    secret = current_app.config.get('SECRET_KEY')
    return URLSafeSerializer(secret, salt='id-hash')


def encode_id(id_value) -> str:
    s = _get_serializer()
    return s.dumps(str(id_value))


def decode_id(hash_str) -> int:
    if not isinstance(hash_str, str) or not hash_str:
        raise ValueError('Invalid ID hash')
    s = _get_serializer()
    try:
        val = s.loads(hash_str)
        return int(val)
    except (BadSignature, TypeError, ValueError) as e:
        raise ValueError('Invalid ID hash') from e
