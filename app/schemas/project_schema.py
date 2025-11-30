from app.extensions import ma
from marshmallow import fields
from .user_schema import UserListSchema

class ContributorProjectListSchema(UserListSchema):
    class Meta:
        fields = ('id', 'avatar_url')

class ContributorProjectDetailSchema(UserListSchema):
    class Meta:
        fields = ('id', 'avatar_url', 'name', 'generation')

class ProjectPreviewSchema(ma.Schema):
    id = fields.Integer()
    filename = fields.String()

class ProjectListSchema(ma.Schema):
    id = fields.Integer()
    title = fields.String()
    status = fields.String()
    short_description = fields.String(allow_none=True)
    preview = fields.Nested(ProjectPreviewSchema, many=True)
    contributors = fields.Method('get_contributors_list')

    # Menampilkan id dan avatar_url
    def get_contributors_list(self, obj):
        users = [c.user for c in (obj.contributors or []) if getattr(c, 'user', None)]
        return ContributorProjectListSchema(many=True).dump(users)

class ProjectDetailSchema(ma.Schema):
    id = fields.Integer()
    title = fields.String()
    preview = fields.Nested(ProjectPreviewSchema, many=True)
    description = fields.String(allow_none=True)
    contributors = fields.Method('get_contributors_detail')

    # Menampilkan id, avatar_url, name, dan generation
    def get_contributors_detail(self, obj):
        users = [c.user for c in (obj.contributors or []) if getattr(c, 'user', None)]
        return ContributorProjectDetailSchema(many=True).dump(users)
