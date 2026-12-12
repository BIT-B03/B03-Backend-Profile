import json

from faker import Faker

from app.models.kick_model import KickRequest
from app.models.project_model import Project
from app.models.setting_model import AppSetting
from app.models.user_model import User


def create_kick_request(
    db_session,
    target_user: User,
    requested_by: User,
    *,
    project: Project | None = None,
    approved_by: list[str] | None = None,
    rejected_by: list[str] | None = None,
    status: str = "pending",
    reason: str | None = None,
) -> KickRequest:
    """Create a KickRequest targeting an existing User."""
    fake = Faker()
    approved = approved_by or []
    rejected = rejected_by or []
    kick_request = KickRequest(
        project_id=project.id if project is not None else None,
        user_id=target_user.id,
        requested_by=requested_by.id,
        approval_count=len(approved),
        approved_by=json.dumps(approved),
        reject_count=len(rejected),
        rejected_by=json.dumps(rejected),
        status=status,
        reason=reason or fake.sentence(),
    )
    db_session.add(kick_request)
    db_session.flush()
    return kick_request


def set_app_setting(db_session, key: str, value: int) -> AppSetting:
    """Create or update an AppSetting key within the active savepoint session."""
    setting = AppSetting.set(key, int(value))
    db_session.flush()
    return setting
