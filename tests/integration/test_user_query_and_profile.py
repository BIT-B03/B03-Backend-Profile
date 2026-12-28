import io
import json
import logging

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage, ImmutableMultiDict

from app.controllers import user_controller
from app.extensions import db
from app.models.user_model import User
from app.utils.file_ops import _resolve_static_abs, _save_upload, delete_files
from app.utils.query_utils import (
    MAX_LIMIT,
    build_filtered_user_query,
    query_user_list,
    query_user_list_with_meta,
)
from tests.factories import create_sosmed, create_user

pytestmark = pytest.mark.integration


def _make_image_bytes(fmt: str = "PNG", color: tuple[int, int, int] = (20, 40, 60)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), color=color).save(buf, format=fmt)
    return buf.getvalue()


def test_build_filtered_user_query_filters_by_search_generation_and_position(db_session):
    mentor = create_user(
        db_session,
        name="Dr. Budi Mentor",
        username="mentor_budi",
        email="budi.mentor@example.test",
        generation=2020,
        position="Mentor",
    )
    coord = create_user(
        db_session,
        name="Citra Lead",
        username="citra_coord",
        email="citra@example.test",
        generation=2024,
        position="Coordinator",
    )
    member = create_user(
        db_session,
        name="Deni Member",
        username="deni_dev",
        email="special.search@example.test",
        generation=2024,
        position="Members",
    )

    assert [u.id for u in build_filtered_user_query(User.query, {"search": "MENTOR"}).all()] == [mentor.id]
    assert [u.id for u in build_filtered_user_query(User.query, {"search": "citra_coord"}).all()] == [coord.id]
    assert [u.id for u in build_filtered_user_query(User.query, {"search": "special.search"}).all()] == [member.id]
    assert {u.id for u in build_filtered_user_query(User.query, {"generation": " 2024 "}).all()} == {
        coord.id,
        member.id,
    }
    assert [u.id for u in build_filtered_user_query(User.query, {"position": " Coordinator "}).all()] == [coord.id]

    with pytest.raises(ValueError, match="generation"):
        build_filtered_user_query(User.query, {"generation": "not-int"})


def test_query_user_list_mentor_first_ordering_and_pagination(db_session):
    gen24_z = create_user(db_session, name="Zara", generation=2024, position="Members")
    gen23_a = create_user(db_session, name="Andi", generation=2023, position="Members")
    mentor = create_user(db_session, name="Wawan Mentor", generation=2025, position="Mentor")
    gen24_b = create_user(db_session, name="Bima", generation=2024, position="Coordinator")

    by_gen_name, total = query_user_list(User.query, {}, order_mode="generation_name")
    assert total == 4
    assert [u.id for u in by_gen_name] == [mentor.id, gen23_a.id, gen24_b.id, gen24_z.id]

    by_id_desc, _ = query_user_list(User.query, {}, order_mode="id_desc")
    assert [u.id for u in by_id_desc] == [mentor.id, gen24_b.id, gen23_a.id, gen24_z.id]

    page1_only, _ = query_user_list(User.query, {"limit": "2"}, order_mode="generation_name")
    assert [u.id for u in page1_only] == [mentor.id, gen23_a.id]

    page2, _ = query_user_list(User.query, {"limit": "2", "page": "2"}, order_mode="generation_name")
    assert [u.id for u in page2] == [gen24_b.id, gen24_z.id]

    with_offset, _ = query_user_list(User.query, {"limit": "1", "offset": "2"}, order_mode="generation_name")
    assert [u.id for u in with_offset] == [gen24_b.id]

    offset_only, _ = query_user_list(User.query, {"offset": "2"}, order_mode="generation_name")
    assert [u.id for u in offset_only] == [gen24_b.id, gen24_z.id]


@pytest.mark.parametrize(
    "bad_args",
    [
        {"limit": "0"},
        {"limit": "-3"},
        {"limit": str(MAX_LIMIT + 1)},
        {"limit": "abc"},
        {"page": "0"},
        {"page": "xyz"},
        {"offset": "-1"},
        {"offset": "xyz"},
    ],
)
def test_query_user_list_rejects_invalid_pagination_params(db_session, bad_args):
    with pytest.raises(ValueError):
        query_user_list(User.query, bad_args)


def test_query_user_list_with_meta_omitted_limit_and_generations_aggregation(db_session):
    items_empty, total_empty, meta_empty = query_user_list_with_meta(User.query, {})
    assert items_empty == []
    assert total_empty == 0
    assert meta_empty == {"page": 1, "limit": 12, "total": 0, "generations": []}

    for idx in range(15):
        create_user(db_session, name=f"User {idx:02d}", generation=2024 if idx < 10 else 2025)

    # Omitted limit returns all 15 users (<= MAX_LIMIT) and aligns meta.limit
    all_items, total, meta_all = query_user_list_with_meta(User.query, {})
    assert total == 15
    assert len(all_items) == 15
    assert meta_all["limit"] == 15
    assert meta_all["page"] == 1
    assert meta_all["generations"] == [
        {"value": 2025, "count": 5},
        {"value": 2024, "count": 10},
    ]

    # Generation filter narrows items/total while keeping global generations pill counts
    args = ImmutableMultiDict([("generation", "2025"), ("limit", "2"), ("page", "2")])
    filtered_items, filtered_total, meta_filtered = query_user_list_with_meta(User.query, args)
    assert filtered_total == 5
    assert len(filtered_items) == 2
    assert meta_filtered["page"] == 2
    assert meta_filtered["limit"] == 2
    assert meta_filtered["generations"] == [
        {"value": 2025, "count": 5},
        {"value": 2024, "count": 10},
    ]


def test_file_ops_resolve_static_abs_and_delete_files_enforce_roots(app, isolated_storage, tmp_path, mocker):
    outside_file = tmp_path / "outside_secret.txt"
    outside_file.write_text("do not delete", encoding="utf-8")

    # delete_files outside app context must return safely without touching files
    delete_files([str(outside_file)])
    assert outside_file.exists()

    png_bytes = _make_image_bytes("PNG")
    avatar_storage = FileStorage(stream=io.BytesIO(png_bytes), filename="avatar.png")
    with app.app_context():
        abs_avatar, url_avatar, filename = _save_upload("avatars", "../99", avatar_storage)
        assert filename.startswith("99_")
        assert _resolve_static_abs(url_avatar) == str((isolated_storage["avatars"] / filename).resolve())
        assert _resolve_static_abs("/static/uploads/../../config.py") is None
        assert _resolve_static_abs("/static/uploads/") is None
        assert _resolve_static_abs("/other/prefix/file.png") is None

        cv_file = isolated_storage["cv"] / "sample_cv.pdf"
        cv_file.write_bytes(b"%PDF-1.4\n")

        # Allowed roots are deleted, outside file & malformed paths are ignored safely
        delete_files([None, "", str(outside_file), abs_avatar, str(cv_file)])
        assert outside_file.exists()
        assert not (isolated_storage["avatars"] / filename).exists()
        assert not cv_file.exists()

        # OSError during remove is handled gracefully
        locked_avatar = isolated_storage["avatars"] / "locked.png"
        locked_avatar.write_bytes(png_bytes)
        mocker.patch("app.utils.file_ops.os.remove", side_effect=OSError("locked"))
        delete_files([str(locked_avatar)])
        assert locked_avatar.exists()


def test_update_my_profile_controller_json_sosmed_and_multipart_avatar_atomic(app, client, db_session, make_auth_headers, isolated_storage):
    user = create_user(db_session, username="profile_user", email="profile@example.test", deskripsi="Awal")
    headers = make_auth_headers(user)

    # 1. JSON update creates Sosmed & maps description -> deskripsi
    resp_json = client.put(
        "/api/user/me",
        headers=headers,
        json={
            "bio": "Bio baru",
            "description": "Deskripsi panjang",
            "sosmed": {"github": "https://github.com/profile_user", "instagram": "@profile_ig"},
        },
    )
    assert resp_json.status_code == 200
    body_json = resp_json.get_json()
    assert body_json["data"]["description"] == "Deskripsi panjang"
    assert body_json["data"]["sosmed"]["github"] == "https://github.com/profile_user"

    # 2. Multipart update with valid JSON sosmed string + avatar PNG upload
    png_bytes = _make_image_bytes("PNG", color=(100, 10, 10))
    resp_mp1 = client.put(
        "/api/user/me",
        headers=headers,
        data={
            "name": "Profile Updated",
            "sosmed": json.dumps({"github": "https://github.com/new_handle", "instagram": ""}),
            "avatar_url": (io.BytesIO(png_bytes), "first.png"),
        },
        content_type="multipart/form-data",
    )
    assert resp_mp1.status_code == 200
    first_avatar = resp_mp1.get_json()["data"]["avatar_url"]
    assert "/" not in first_avatar
    first_path = isolated_storage["avatars"] / first_avatar
    assert first_path.exists()

    # 3. Upload second WEBP avatar deletes first avatar after commit succeeds
    webp_bytes = _make_image_bytes("WEBP", color=(10, 100, 10))
    resp_mp2 = client.put(
        "/api/user/me",
        headers=headers,
        data={
            "sosmed": "",
            "avatar_url": (io.BytesIO(webp_bytes), "second.webp"),
        },
        content_type="multipart/form-data",
    )
    assert resp_mp2.status_code == 200
    second_avatar = resp_mp2.get_json()["data"]["avatar_url"]
    assert second_avatar.endswith(".webp")
    assert (isolated_storage["avatars"] / second_avatar).exists()
    assert not first_path.exists()

    # 4. Malformed multipart sosmed JSON rejected with 400
    assert (
        client.put(
            "/api/user/me",
            headers=headers,
            data={"sosmed": "{broken"},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/user/me",
            headers=headers,
            data={"sosmed": '["not", "a", "dict"]'},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert client.put("/api/user/me", headers=headers, json=["not", "a", "dict"]).status_code == 400


def test_update_my_profile_controller_rollback_cleans_new_avatar_and_keeps_old(
    client, db_session, make_auth_headers, isolated_storage, mocker, caplog
):
    other = create_user(db_session, username="taken_name", email="taken@example.test")
    user = create_user(db_session, username="owner_user", email="owner@example.test")
    create_sosmed(db_session, user, github="https://github.com/owner")

    headers = make_auth_headers(user)
    initial_png = _make_image_bytes("PNG", color=(1, 2, 3))
    res_init = client.put(
        "/api/user/me",
        headers=headers,
        data={"avatar_url": (io.BytesIO(initial_png), "keep.png")},
        content_type="multipart/form-data",
    )
    assert res_init.status_code == 200
    keep_filename = res_init.get_json()["data"]["avatar_url"]
    keep_path = isolated_storage["avatars"] / keep_filename
    assert keep_path.exists()

    # IntegrityError rollback removes newly uploaded avatar and preserves old avatar
    new_png = _make_image_bytes("PNG", color=(250, 250, 10))
    resp_conflict = client.put(
        "/api/user/me",
        headers=headers,
        data={"username": other.username, "avatar_url": (io.BytesIO(new_png), "new.png")},
        content_type="multipart/form-data",
    )
    assert resp_conflict.status_code == 409
    assert "sqlite" not in resp_conflict.get_data(as_text=True).lower()
    assert keep_path.exists()
    assert list(isolated_storage["avatars"].iterdir()) == [keep_path]

    # Unexpected commit exception -> 500 scrubbed, new file deleted, old file kept
    caplog.set_level(logging.ERROR)
    mocker.patch.object(db.session, "commit", side_effect=RuntimeError("SECRET_SQL_CRASH_TEXT"))
    resp_err = client.put(
        "/api/user/me",
        headers=headers,
        data={"bio": "Trigger crash", "avatar_url": (io.BytesIO(new_png), "crash.png")},
        content_type="multipart/form-data",
    )
    assert resp_err.status_code == 500
    assert "SECRET_SQL_CRASH_TEXT" not in resp_err.get_data(as_text=True)
    assert keep_path.exists()
    assert list(isolated_storage["avatars"].iterdir()) == [keep_path]


def test_public_user_controllers_bubble_errors_to_global_handler(app, client, db_session, make_auth_headers, mocker, caplog):
    caplog.set_level(logging.ERROR)
    user = create_user(db_session, username="err_trace_user", email="errtrace@example.test")
    headers = make_auth_headers(user)

    with app.app_context():
        from app.utils.id_hash import encode_id

        user_hash = encode_id(user.id)

    mocker.patch.object(user_controller, "query_user_list_with_meta", side_effect=RuntimeError("RAW_ERR_1"))
    resp1 = client.get("/api/userPublic/users", headers={"X-Request-ID": "trace-list-500"})
    assert resp1.status_code == 500
    body1 = resp1.get_json()
    assert body1["request_id"] == "trace-list-500"
    assert resp1.headers["X-Request-ID"] == "trace-list-500"
    assert "RAW_ERR_1" not in resp1.get_data(as_text=True)

    mocker.patch.object(db.session, "get", side_effect=RuntimeError("RAW_ERR_2"))
    resp2 = client.get(f"/api/userPublic/users/{user_hash}", headers={"X-Request-ID": "trace-detail-500"})
    assert resp2.status_code == 500
    assert resp2.get_json()["request_id"] == "trace-detail-500"
    assert "RAW_ERR_2" not in resp2.get_data(as_text=True)

    mocker.patch.object(user_controller, "_parse_user_identity", side_effect=RuntimeError("RAW_ERR_3"))
    resp3 = client.get("/api/user/me", headers={**headers, "X-Request-ID": "trace-me-500"})
    assert resp3.status_code == 500
    assert resp3.get_json()["request_id"] == "trace-me-500"
    assert "RAW_ERR_3" not in resp3.get_data(as_text=True)

    # Developer logs contain matching request_ids and underlying error details
    for trace_id, raw_msg in (
        ("trace-list-500", "RAW_ERR_1"),
        ("trace-detail-500", "RAW_ERR_2"),
        ("trace-me-500", "RAW_ERR_3"),
    ):
        assert trace_id in caplog.text
        assert raw_msg in caplog.text
