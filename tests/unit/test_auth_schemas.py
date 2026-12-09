import pytest

from app.schemas.auth_schema import (
    ForgotPasswordResponseSchema,
    LoginResponseSchema,
    LogoutResponseSchema,
    RegisterResponseSchema,
    ResetPasswordResponseSchema,
    VerifyTokenResponseSchema,
)

pytestmark = pytest.mark.unit


def test_auth_response_schemas_dump():
    reg = RegisterResponseSchema().dump({'message': 'OK', 'user_id': 1, 'hashed_id': 'abc'})
    assert reg == {'message': 'OK', 'user_id': 1, 'hashed_id': 'abc'}

    logout = LogoutResponseSchema().dump({'message': 'Logged out'})
    assert logout == {'message': 'Logged out'}

    login_superuser = LoginResponseSchema().dump(
        {
            'access_token': 'tok',
            'user_id': None,
            'hashed_id': None,
            'role': 'superuser',
            'position': None,
            'name': 'Root',
            'email': 'root@test.local',
        }
    )
    assert login_superuser['role'] == 'superuser'
    assert login_superuser['user_id'] is None

    forgot = ForgotPasswordResponseSchema().dump({'message': 'Accepted'})
    assert forgot == {'message': 'Accepted'}

    verify = VerifyTokenResponseSchema().dump({'valid': True, 'message': 'Token valid.'})
    assert verify == {'valid': True, 'message': 'Token valid.'}

    reset = ResetPasswordResponseSchema().dump({'message': 'Reset done.'})
    assert reset == {'message': 'Reset done.'}
