import pytest

import app.controllers.project_controller as project_controller
import app.controllers.user_controller as user_controller
import app.routes.project_routes as project_routes
import app.routes.user_routes as user_routes
import app.utils.file_ops as file_ops


@pytest.fixture(scope="function")
def isolated_storage(app, tmp_path, monkeypatch):
    """Redirect public and private (CV) upload directories into pytest tmp_path."""
    fake_root = tmp_path / "project_root"
    public_uploads = fake_root / "static" / "uploads"
    avatars_dir = public_uploads / "avatars"
    display_dir = public_uploads / "display"
    thumbnails_dir = public_uploads / "thumbnails"
    previews_dir = public_uploads / "previews"

    fake_app_static = tmp_path / "app_static"
    cv_dir = fake_app_static / "uploads" / "cv"

    for directory in (avatars_dir, display_dir, thumbnails_dir, previews_dir, cv_dir):
        directory.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(file_ops, "_project_root", lambda: str(fake_root))
    monkeypatch.setattr(user_controller, "get_avatar_dir", lambda: str(avatars_dir))
    monkeypatch.setattr(user_controller, "get_display_dir", lambda: str(display_dir))
    monkeypatch.setattr(user_routes, "get_avatar_dir", lambda: str(avatars_dir))
    monkeypatch.setattr(user_routes, "get_display_dir", lambda: str(display_dir))
    monkeypatch.setattr(project_controller, "get_previews_dir", lambda: str(previews_dir))
    monkeypatch.setattr(project_controller, "get_thumbnails_dir", lambda: str(thumbnails_dir))
    monkeypatch.setattr(project_routes, "get_previews_dir", lambda: str(previews_dir))
    monkeypatch.setattr(project_routes, "get_thumbnails_dir", lambda: str(thumbnails_dir))
    monkeypatch.setattr(app, "static_folder", str(fake_app_static))

    return {
        "root": fake_root,
        "app_static": fake_app_static,
        "avatars": avatars_dir,
        "display": display_dir,
        "thumbnails": thumbnails_dir,
        "previews": previews_dir,
        "cv": cv_dir,
    }
