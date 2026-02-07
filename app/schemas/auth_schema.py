from app.extensions import ma
from marshmallow import fields

class RegisterResponseSchema(ma.Schema):
    message = fields.String()
    user_id = fields.Integer(allow_none=True)
    hashed_id = fields.String(allow_none=True)

class LogoutResponseSchema(ma.Schema):
    message = fields.String()

class LoginResponseSchema(ma.Schema):
    access_token = fields.String()
    user_id = fields.Integer(allow_none=True)
    hashed_id = fields.String(allow_none=True)
    role = fields.String()
    position = fields.String(allow_none=True)
    name = fields.String(allow_none=True)
    email = fields.Email(allow_none=True)

class ForgotPasswordResponseSchema(ma.Schema):
    message = fields.String()

class VerifyTokenResponseSchema(ma.Schema):
    valid = fields.Boolean()
    message = fields.String()

class ResetPasswordResponseSchema(ma.Schema):
    message = fields.String()
