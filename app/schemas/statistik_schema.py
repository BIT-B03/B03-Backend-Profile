from app.extensions import ma
from marshmallow import fields
from app.schemas.project_schema import ProjectRecentSchema


class StatsBlockSchema(ma.Schema):
    total = fields.Integer(required=True)
    completed = fields.Integer(required=True)
    completion_rate = fields.Float(required=True)
    on_progress = fields.Integer(required=True)
    on_progress_rate = fields.Float(required=True)


class DashboardStatsSchema(ma.Schema):
    projects = ma.Nested(StatsBlockSchema, required=True)
    contributors = ma.Nested(StatsBlockSchema, required=True)
    overall = ma.Nested(StatsBlockSchema, required=True)
    recent_projects = ma.Nested(ProjectRecentSchema, many=True, required=True)
