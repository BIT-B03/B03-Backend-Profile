from app.extensions import ma
from marshmallow import fields, INCLUDE

class KickRequestSchema(ma.Schema):
    id = fields.Integer()
    project_id = fields.Integer(allow_none=True)
    user_id = fields.Integer()
    requested_by = fields.Integer()
    mentor_approved = fields.Boolean(allow_none=True)
    koordinator_approved = fields.Boolean(allow_none=True)
    koordinator_approval_count = fields.Integer(allow_none=True)
    approved_by = fields.String(allow_none=True)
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
