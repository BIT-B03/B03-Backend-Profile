import io

import pytest
from PIL import Image
from sqlalchemy.exc import IntegrityError
from werkzeug.datastructures import FileStorage

from app.extensions import scheduler
from app.models import AppSetting, Pelamar, Project, User
from app.utils import email_service
from app.utils.file_ops import _save_upload
from tests.factories import (
    create_contributor,
    create_kick_request,
    create_pelamar,
    create_project,
    create_project_preview,
    create_sosmed,
    create_user,
    set_app_setting,
)

pytestmark = pytest.mark.integration


def test_apscheduler_is_disabled_in_testing_mode():
    assert scheduler.running is False


def test_factories_and_commit_inside_savepoint_step1(db_session):
    creator = create_user(db_session, username="smoke_creator_1", email="smoke1@example.test")
    member = create_user(db_session, role="user", position="Coordinator")
    admin = create_user(db_session, role="admin", position="Mentor")
    create_sosmed(db_session, creator)
    pelamar = create_pelamar(db_session)
    project = create_project(db_session, creator)
    create_contributor(db_session, project, member)
    create_project_preview(db_session, project)
    create_kick_request(db_session, member, admin, project=project)
    set_app_setting(db_session, "default_generation", 2025)

    db_session.commit()

    creator.bio = "updated after first commit"
    db_session.commit()

    assert User.query.filter_by(username="smoke_creator_1").one().bio == "updated after first commit"
    assert Pelamar.query.filter_by(id=pelamar.id).count() == 1
    assert AppSetting.get("default_generation") == 2025


def test_savepoint_rollback_leaves_database_clean_step2(db_session):
    assert User.query.count() == 0
    assert Project.query.count() == 0
    assert Pelamar.query.count() == 0
    assert AppSetting.query.count() == 0


def test_sqlite_foreign_key_constraint_is_enforced(db_session):
    orphan = Project(title="Orphan Project", created_by=999999)
    db_session.add(orphan)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_fakeredis_supports_rate_limit_and_reset_ops_step1(mock_redis):
    assert bool(mock_redis.set("rl:fp:cool:abc", "1", nx=True, ex=60)) is True
    assert bool(mock_redis.set("rl:fp:cool:abc", "1", nx=True, ex=60)) is False

    with mock_redis.pipeline() as pipe:
        pipe.incr("rl:fp:ip:xyz")
        pipe.ttl("rl:fp:ip:xyz")
        count, ttl = pipe.execute()

    assert count == 1
    assert ttl == -1


def test_fakeredis_flushed_between_tests_step2(mock_redis):
    assert mock_redis.get("rl:fp:cool:abc") is None
    assert mock_redis.get("rl:fp:ip:xyz") is None


def test_mock_email_captures_outbound_without_smtp(app, mock_email_service):
    with app.app_context():
        email_service.get_email_service().send_reset_password(
            "user@example.test", "http://localhost:3000/reset?token=abc"
        )

    assert len(mock_email_service.outbox) == 1
    sent = mock_email_service.outbox[0]
    assert sent["kind"] == "reset_password"
    assert sent["to"] == "user@example.test"


def test_isolated_storage_writes_only_to_tmp_path(isolated_storage):
    img_buf = io.BytesIO()
    Image.new("RGB", (4, 4), color=(10, 20, 30)).save(img_buf, format="PNG")
    png_bytes = img_buf.getvalue()
    fake_file = FileStorage(stream=io.BytesIO(png_bytes), filename="avatar.png")
    abs_path, url_path, filename = _save_upload("avatars", "42", fake_file)

    expected_file = isolated_storage["avatars"] / filename
    assert abs_path == str(expected_file)
    assert expected_file.exists()
    assert expected_file.read_bytes() == png_bytes
    assert url_path == f"/static/uploads/avatars/{filename}"
