from app.extensions import ma
from marshmallow import fields


class UserListSchema(ma.Schema):
    id = fields.Integer()
    name = fields.String()
    generation = fields.String()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)


class SosmedSchema(ma.Schema):
    github = fields.String(allow_none=True)
    linkedin = fields.String(allow_none=True)
    instagram = fields.String(allow_none=True)
    facebook = fields.String(allow_none=True)
    youtube = fields.String(allow_none=True)


class UserDetailSchema(ma.Schema):
    id = fields.Integer()
    name = fields.String()
    username = fields.String()
    email = fields.Email()
    generation = fields.String()
    bio = fields.String(allow_none=True)
    description = fields.String(allow_none=True)
    role = fields.String()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    sosmed = ma.Nested(SosmedSchema)


class UserDetailPublicSchema(ma.Schema):
    id = fields.Integer()
    name = fields.String()
    username = fields.String()
    email = fields.Email()
    generation = fields.String()
    bio = fields.String(allow_none=True)
    description = fields.String(allow_none=True)
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    sosmed = ma.Nested(SosmedSchema)

# Admin list schema (includes role and email)
class UserAdminListSchema(ma.Schema):
    id = fields.Integer()
    name = fields.String()
    generation = fields.String()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    role = fields.String()
