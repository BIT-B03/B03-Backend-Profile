from flask import jsonify
from flask_jwt_extended import get_jwt_identity
from sqlalchemy import or_
from sqlalchemy.orm import joinedload

from app.models.project_model import Project
from app.models.contributors_model import Contributor
from app.schemas.statistik_schema import DashboardStatsSchema
from app.utils.statistik_utils import safe_rate


def get_my_dashboard_stats_controller():
    try:
        identity = get_jwt_identity()
        try:
            user_id = int(identity)
        except Exception:
            # Example: superuser identity is a string ("Superuser")
            empty = {
                "projects": {"total": 0, "completed": 0, "completion_rate": 0.0, "on_progress": 0, "on_progress_rate": 0.0},
                "contributors": {"total": 0, "completed": 0, "completion_rate": 0.0, "on_progress": 0, "on_progress_rate": 0.0},
                "overall": {"total": 0, "completed": 0, "completion_rate": 0.0, "on_progress": 0, "on_progress_rate": 0.0},
                "recent_projects": [],
            }
            return jsonify({
                "message": "Statistik dashboard tidak tersedia untuk akun ini.",
                "data": DashboardStatsSchema().dump(empty),
            }), 403

        total_projects = Project.query.filter(Project.created_by == user_id).count()
        completed_projects = Project.query.filter(
            Project.created_by == user_id,
            Project.status == "completed",
        ).count()
        on_progress_projects = max(total_projects - completed_projects, 0)
        total_contributions = (
            Contributor.query
            .join(Project, Contributor.project_id == Project.id)
            .filter(Contributor.user_id == user_id, Project.created_by != user_id)
            .count()
        )

        completed_contributions = (
            Contributor.query
            .join(Project, Contributor.project_id == Project.id)
            .filter(
                Contributor.user_id == user_id,
                Project.created_by != user_id,
                Project.status == "completed",
            )
            .count()
        )
        on_progress_contributions = max(total_contributions - completed_contributions, 0)

        project_rate = safe_rate(completed_projects, total_projects)
        contrib_rate = safe_rate(completed_contributions, total_contributions)
        project_on_progress_rate = safe_rate(on_progress_projects, total_projects)
        contrib_on_progress_rate = safe_rate(on_progress_contributions, total_contributions)

        overall_total = total_projects + total_contributions
        overall_completed = completed_projects + completed_contributions
        overall_on_progress = max(overall_total - overall_completed, 0)
        overall_rate = safe_rate(overall_completed, overall_total)
        overall_on_progress_rate = safe_rate(overall_on_progress, overall_total)

        recent_projects = (
            Project.query
            .options(
                joinedload(Project.creator),
                joinedload(Project.contributors).joinedload(Contributor.user),
            )
            .filter(
                or_(
                    Project.created_by == user_id,
                    Project.contributors.any(Contributor.user_id == user_id),
                )
            )
            .order_by(Project.created_at.desc())
            .limit(10)
            .all()
        )

        stats = {
            "projects": {
                "total": total_projects,
                "completed": completed_projects,
                "completion_rate": project_rate,
                "on_progress": on_progress_projects,
                "on_progress_rate": project_on_progress_rate,
            },
            "contributors": {
                "total": total_contributions,
                "completed": completed_contributions,
                "completion_rate": contrib_rate,
                "on_progress": on_progress_contributions,
                "on_progress_rate": contrib_on_progress_rate,
            },
            "overall": {
                "total": overall_total,
                "completed": overall_completed,
                "completion_rate": overall_rate,
                "on_progress": overall_on_progress,
                "on_progress_rate": overall_on_progress_rate,
            },
            "recent_projects": recent_projects,
        }

        return jsonify({
            "message": "Statistik dashboard berhasil diambil",
            "data": DashboardStatsSchema().dump(stats),
        }), 200

    except Exception as e:
        return jsonify({
            "message": f"Terjadi kesalahan server: {str(e)}",
        }), 500
