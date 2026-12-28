import io
import json
import logging

import pytest
from PIL import Image

from app.utils.id_hash import encode_id
from tests.factories import create_sosmed, create_user

pytestmark = pytest.mark.e2e


def _make_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (10, 10), color=(45, 95, 190)).save(buf, format="PNG")
    return buf.getvalue()


def test_e2e_public_users_list_detail_and_superuser_visibility(app, client, db_session):
    mentor = create_user(
        db_session,
        name="Mentor Alpha",
        username="mentor_alpha",
        generation=2021,
        position="Mentor",
        deskripsi="Pembimbing komunitas",
    )
    member = create_user(
        db_session,
        name="Member Beta",
        username="member_beta",
        email="beta@example.test",
        generation=2024,
        position="Members",
        deskripsi="Kontributor utama",
    )
    create_sosmed(db_session, member, github="https://github.com/beta")
    superuser_row = create_user(
        db_session,
        name="Root User Row",
        username="root_row",
        generation=2020,
        role="superuser",
        position="Coordinator",
    )

    resp_list = client.get("/api/userPublic/users?limit=10&page=1")
    assert resp_list.status_code == 200
    body_list = resp_list.get_json()
    assert body_list["count"] == 3
    assert body_list["meta"]["limit"] == 10
    assert body_list["data"][0]["name"] == "Mentor Alpha"
    names = [item["name"] for item in body_list["data"]]
    assert "Root User Row" in names
    for item in body_list["data"]:
        assert "password" not in item
        assert "id" not in item
        assert "hashed_id" in item

    assert client.get("/api/userPublic/users?limit=101").status_code == 400
    assert client.get("/api/userPublic/users?generation=invalid").status_code == 400

    with app.app_context():
        member_hash = encode_id(member.id)
        superuser_hash = encode_id(superuser_row.id)
        missing_hash = encode_id(999999)

    resp_detail = client.get(f"/api/userPublic/users/{member_hash}")
    assert resp_detail.status_code == 200
    detail_data = resp_detail.get_json()["data"]
    assert detail_data["username"] == "member_beta"
    assert detail_data["email"] == "beta@example.test"
    assert detail_data["description"] == "Kontributor utama"
    assert detail_data["sosmed"]["github"] == "https://github.com/beta"
    assert "password" not in detail_data
    assert "role" not in detail_data
    assert "id" not in detail_data

    assert client.get(f"/api/userPublic/users/{superuser_hash}").status_code == 200
    assert client.get("/api/userPublic/users/tampered-invalid-hash").status_code == 400

    resp_missing = client.get(f"/api/userPublic/users/{missing_hash}")
    assert resp_missing.status_code == 404
    assert "999999" not in resp_missing.get_data(as_text=True)

    with app.app_context():
        assert encode_id(mentor.id)


def test_e2e_public_avatar_and_display_serving_and_anti_traversal(client, isolated_storage):
    png_bytes = _make_png_bytes()
    (isolated_storage["avatars"] / "sample_avatar.png").write_bytes(png_bytes)
    (isolated_storage["display"] / "sample_display.png").write_bytes(png_bytes)

    resp_avatar = client.get("/api/userPublic/avatars/sample_avatar.png")
    assert resp_avatar.status_code == 200
    assert resp_avatar.data == png_bytes

    resp_display = client.get("/api/userPublic/display/sample_display.png")
    assert resp_display.status_code == 200
    assert resp_display.data == png_bytes

    assert client.get("/api/userPublic/avatars/nonexistent.png").status_code == 404
    assert client.get("/api/userPublic/display/nonexistent.png").status_code == 404

    for traversal in (
        "/api/userPublic/avatars/../../config.py",
        "/api/userPublic/avatars/..%2F..%2Fconfig.py",
        "/api/userPublic/display/../../config.py",
        "/api/userPublic/display/..%2F..%2F..%2Fetc%2Fpasswd",
    ):
        resp_trav = client.get(traversal)
        assert resp_trav.status_code in (400, 404)
        assert "SECRET_KEY" not in resp_trav.get_data(as_text=True)


def test_e2e_me_endpoints_auth_superuser_mass_assignment_and_privacy(
    app, client, db_session, make_auth_headers, superuser_headers, isolated_storage, caplog
):
    caplog.set_level(logging.INFO)
    app_secret = app.config["SECRET_KEY"]
    user_pw = "MyStrongSecretPass9!"
    other = create_user(db_session, username="existing_peer", email="peer@example.test")
    user = create_user(
        db_session,
        name="Regular Member",
        username="regular_member",
        password=user_pw,
        email="regular@example.test",
        generation=2024,
        role="user",
        position="Members",
        deskripsi="Deskripsi awal",
    )
    user_headers = make_auth_headers(user)

    # Unauthenticated access rejected
    assert client.get("/api/user/me").status_code == 401
    assert client.put("/api/user/me", json={"bio": "x"}).status_code == 401

    # Built-in Superuser rejected safely with 403
    assert client.get("/api/user/me", headers=superuser_headers).status_code == 403
    assert client.put("/api/user/me", headers=superuser_headers, json={"bio": "x"}).status_code == 403

    # Non-existent numeric identity token -> 404
    ghost_headers = make_auth_headers(identity="999999", role="user", position="Members")
    assert client.get("/api/user/me", headers=ghost_headers).status_code == 404
    assert client.put("/api/user/me", headers=ghost_headers, json={"bio": "ghost"}).status_code == 404

    # Normal GET /api/user/me
    resp_me = client.get("/api/user/me", headers=user_headers)
    assert resp_me.status_code == 200
    me_data = resp_me.get_json()["data"]
    assert me_data["username"] == "regular_member"
    assert me_data["role"] == "user"
    assert me_data["description"] == "Deskripsi awal"
    assert "password" not in me_data

    # Mass assignment ignored on PUT /api/user/me (including string avatar_url without file upload)
    resp_mass = client.put(
        "/api/user/me",
        headers=user_headers,
        json={
            "bio": "Bio updated safely",
            "avatar_url": "hacked_avatar.png",
            "role": "admin",
            "position": "Mentor",
            "generation": 1990,
            "password": "HackedPassword123!",
        },
    )
    assert resp_mass.status_code == 200
    updated_data = resp_mass.get_json()["data"]
    assert updated_data["bio"] == "Bio updated safely"
    assert updated_data["role"] == "user"
    assert updated_data["position"] == "Members"
    assert updated_data["generation"] == 2024

    # Multipart avatar + sosmed JSON string succeeds and uploaded avatar is servable
    png_bytes = _make_png_bytes()
    resp_upload = client.put(
        "/api/user/me",
        headers=user_headers,
        data={
            "description": "Updated via multipart",
            "sosmed": json.dumps({"github": "https://github.com/regular_member"}),
            "avatar_url": (io.BytesIO(png_bytes), "avatar.png"),
        },
        content_type="multipart/form-data",
    )
    assert resp_upload.status_code == 200
    avatar_name = resp_upload.get_json()["data"]["avatar_url"]
    assert (isolated_storage["avatars"] / avatar_name).exists()
    assert client.get(f"/api/userPublic/avatars/{avatar_name}").status_code == 200

    # Invalid uploads (.gif, .svg, spoofed .png) rejected with 400
    assert (
        client.put(
            "/api/user/me",
            headers=user_headers,
            data={"avatar_url": (io.BytesIO(b"GIF89a"), "anim.gif")},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/user/me",
            headers=user_headers,
            data={"avatar_url": (io.BytesIO(b"<svg/>"), "xss.svg")},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )
    assert (
        client.put(
            "/api/user/me",
            headers=user_headers,
            data={"avatar_url": (io.BytesIO(b"not an image"), "fake.png")},
            content_type="multipart/form-data",
        ).status_code
        == 400
    )

    # Dangerous sosmed URL scheme rejected with 400
    assert (
        client.put(
            "/api/user/me",
            headers=user_headers,
            json={"sosmed": {"instagram": "javascript:alert(1)"}},
        ).status_code
        == 400
    )

    # Duplicate email returns 409 without leaking SQL details
    resp_dup = client.put(
        "/api/user/me",
        headers=user_headers,
        json={"email": other.email},
    )
    assert resp_dup.status_code == 409

    # Aturan F: no secrets or passwords leaked in responses or logs
    combined_responses = (
        resp_me.get_data(as_text=True)
        + resp_mass.get_data(as_text=True)
        + resp_upload.get_data(as_text=True)
        + resp_dup.get_data(as_text=True)
    )
    for sensitive in (user_pw, user.password, app_secret, "Traceback"):
        assert sensitive not in combined_responses
        assert sensitive not in caplog.text
