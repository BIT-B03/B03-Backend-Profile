from app.extensions import ma
from marshmallow import fields

class KickRequestSchema(ma.Schema):
    id = fields.Integer()
    project_id = fields.Integer()
    user_id = fields.Integer()
    requested_by = fields.Integer()
    status = fields.String()
    pembimbing_approved = fields.Boolean()
    koordinator_approved = fields.Boolean()
    created_at = fields.DateTime(allow_none=True)

class KickRequestCreateResponseSchema(ma.Schema):
    message = fields.String()
    request_id = fields.Integer()
    status = fields.String()

class KickRequestApproveResponseSchema(ma.Schema):
    message = fields.String()
    request_id = fields.Integer()
    status = fields.String()
    pembimbing_approved = fields.Boolean()
    koordinator_approved = fields.Boolean()

class KickRequestListResponseSchema(ma.Schema):
    count = fields.Integer()
    requests = fields.Nested(KickRequestSchema, many=True)
