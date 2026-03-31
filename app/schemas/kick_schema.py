from app.extensions import ma
from marshmallow import fields, INCLUDE
from app.utils.id_hash import encode_id

class KickRequestSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    project_id = fields.Integer(allow_none=True)
    requested_by = fields.Integer()
    mentor_approved = fields.Boolean(allow_none=True)
    koordinator_approved = fields.Boolean(allow_none=True)
    co_coordinator_approved = fields.Boolean(allow_none=True)
    approval_count = fields.Integer(allow_none=True)
    approved_by = fields.String(allow_none=True)
    reject_count = fields.Integer(allow_none=True)
    rejected_by = fields.String(allow_none=True)
    status = fields.String(allow_none=True)
    reason = fields.String(allow_none=True)
    created_at = fields.DateTime(allow_none=True)

class KickCreateSchema(ma.Schema):
    class Meta:
        unknown = INCLUDE
    reason = fields.String(required=True)

class KickRequestListSchema(KickRequestSchema):
    user_name = fields.String(allow_none=True)
    user_username = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
