import uuid

from faker import Faker

from app.models.contributors_model import Contributor
from app.models.project_model import Project
from app.models.project_preview_model import ProjectPreview
from app.models.user_model import User


def create_project(
    db_session,
    creator: User,
    *,
    title: str | None = None,
    status: str = "on_progress",
    description: str | None = None,
    short_description: str | None = None,
    thumbnail: str | None = None,
    created_at=None,
) -> Project:
    """Create a Project attached to an existing parent User."""
    fake = Faker()
    suffix = uuid.uuid4().hex[:6]
    project = Project(
        title=title or f"{fake.catch_phrase()} {suffix}",
        status=status,
        description=description if description is not None else fake.paragraph(),
        short_description=short_description if short_description is not None else fake.sentence(),
        created_by=creator.id,
        thumbnail=thumbnail,
    )
    if created_at is not None:
        project.created_at = created_at
    db_session.add(project)
    db_session.flush()
    return project


def create_contributor(db_session, project: Project, user: User) -> Contributor:
    """Attach an existing User as a Contributor to an existing Project."""
    contributor = Contributor(project_id=project.id, user_id=user.id)
    db_session.add(contributor)
    db_session.flush()
    return contributor


def create_project_preview(
    db_session,
    project: Project,
    *,
    filename: str | None = None,
) -> ProjectPreview:
    """Attach a ProjectPreview filename record to an existing Project."""
    preview = ProjectPreview(
        project_id=project.id,
        filename=filename or f"{project.id}_{uuid.uuid4().hex}.png",
    )
    db_session.add(preview)
    db_session.flush()
    return preview
