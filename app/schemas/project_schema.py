from app.extensions import ma
from marshmallow import fields
from .user_schema import UserListSchema
from app.utils.id_hash import encode_id


# Input schema used for create/update requests
class ProjectCreateSchema(ma.Schema):
    title = fields.String(required=True)
    description = fields.String(allow_none=True)
    short_description = fields.String(allow_none=True)
    thumbnail = fields.String(allow_none=True)
    status = fields.String(allow_none=True)
    created_by = fields.Integer(required=True)
    contributors = fields.List(fields.Integer(), required=True)


class ProjectEditSchema(ma.Schema):
    title = fields.String()
    description = fields.String(allow_none=True)
    short_description = fields.String(allow_none=True)
    thumbnail = fields.String(allow_none=True)
    status = fields.String(allow_none=True)
    created_by = fields.Integer(allow_none=True)
    contributors = fields.List(fields.Integer())

class ContributorProjectListSchema(UserListSchema):
    class Meta:
        fields = ('hashed_id', 'avatar_url')

class ContributorProjectDetailSchema(UserListSchema):
    class Meta:
        fields = ('hashed_id', 'avatar_url', 'name', 'generation')

class ProjectPreviewSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    filename = fields.String()

class ProjectListSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    title = fields.String()
    status = fields.String()
    short_description = fields.String(allow_none=True)
    thumbnail = fields.String()
    contributors = fields.Method('get_contributors_list')
    creator = fields.Nested(UserListSchema, allow_none=True)

    # Menampilkan id dan avatar_url
    def get_contributors_list(self, obj):
        users = [c.user for c in (obj.contributors or []) if getattr(c, 'user', None)]
        return ContributorProjectListSchema(many=True).dump(users)

class ProjectDetailSchema(ma.Schema):
    hashed_id = fields.Function(lambda obj: encode_id(getattr(obj, 'id')) if getattr(obj, 'id', None) is not None else None)
    title = fields.String()
    creator = fields.Nested(UserListSchema, allow_none=True)
    preview = fields.Nested(ProjectPreviewSchema, many=True)
    description = fields.String(allow_none=True)
    contributors = fields.Method('get_contributors_detail')

    # Menampilkan id, avatar_url, name, dan generation
    def get_contributors_detail(self, obj):
        users = [c.user for c in (obj.contributors or []) if getattr(c, 'user', None)]
        return ContributorProjectDetailSchema(many=True).dump(users)
