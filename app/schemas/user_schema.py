from app.extensions import ma
from marshmallow import fields
from app.utils.id_hash import encode_id


class UserListSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    name = fields.String()
    generation = fields.Integer()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)


class SosmedSchema(ma.Schema):
    github = fields.String(allow_none=True)
    linkedin = fields.String(allow_none=True)
    instagram = fields.String(allow_none=True)
    facebook = fields.String(allow_none=True)
    youtube = fields.String(allow_none=True)


class UserDetailSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    name = fields.String()
    username = fields.String()
    email = fields.Email()
    generation = fields.Integer()
    bio = fields.String(allow_none=True)
    description = fields.String(allow_none=True)
    role = fields.String()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)
    sosmed = ma.Nested(SosmedSchema)


class UserDetailPublicSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    name = fields.String()
    username = fields.String()
    email = fields.Email()
    generation = fields.Integer()
    bio = fields.String(allow_none=True)
    description = fields.String(allow_none=True)
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)
    sosmed = ma.Nested(SosmedSchema)

# Admin list schema (includes role and email)
class UserAdminListSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    name = fields.String()
    generation = fields.Integer()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)
    role = fields.String()

class UserUpdateSchema(ma.Schema):
    name = fields.String()
    username = fields.String()
    email = fields.Email()
    bio = fields.String(allow_none=True)
    description = fields.String(allow_none=True)
    sosmed = ma.Nested(SosmedSchema, allow_none=True)

class AdminUserUpdateSchema(ma.Schema):
    name = fields.String()
    username = fields.String()
    email = fields.Email()
    generation = fields.Integer()
    bio = fields.String(allow_none=True)
    description = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)