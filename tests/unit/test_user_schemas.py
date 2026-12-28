from types import SimpleNamespace

import pytest
from flask import Flask
from marshmallow import ValidationError

from app.schemas.user_schema import (
    AdminUserUpdateSchema,
    SosmedSchema,
    UserAdminListSchema,
    UserDetailPublicSchema,
    UserDetailSchema,
    UserListSchema,
    UserUpdateSchema,
)
from app.utils.id_hash import decode_id

pytestmark = pytest.mark.unit


def _make_mini_app():
    mini_app = Flask(__name__)
    mini_app.config["SECRET_KEY"] = "unit-test-secret-key-at-least-32-bytes"
    return mini_app


def test_user_update_schema_accepts_valid_payload_and_excludes_sensitive_fields():
    schema = UserUpdateSchema()
    payload = {
        "name": "Alice Member",
        "username": "alice_m",
        "email": "alice@example.test",
        "bio": "Backend developer",
        "description": "Menulis API Flask",
        "sosmed": {
            "github": "https://github.com/alice",
            "linkedin": "alice-in",
            "instagram": "@alice",
            "facebook": "",
            "youtube": None,
            "tiktok": "@ignored",
        },
        "role": "admin",
        "position": "Mentor",
        "generation": 1999,
        "password": "hacked_password",
        "id": 999,
        "avatar_url": "evil.png",
        "display_url": "evil_display.png",
    }

    loaded = schema.load(payload)

    assert loaded["name"] == "Alice Member"
    assert loaded["username"] == "alice_m"
    assert loaded["email"] == "alice@example.test"
    assert loaded["description"] == "Menulis API Flask"
    assert loaded["sosmed"] == {
        "github": "https://github.com/alice",
        "linkedin": "alice-in",
        "instagram": "@alice",
        "facebook": "",
        "youtube": None,
    }
    for forbidden in ("role", "position", "generation", "password", "id", "avatar_url", "display_url"):
        assert forbidden not in loaded


@pytest.mark.parametrize(
    "bad_payload,expected_field",
    [
        ({"email": "not-an-email"}, "email"),
        ({"name": "   "}, "name"),
        ({"username": ""}, "username"),
        ({"name": "a" * 101}, "name"),
        ({"username": "u" * 81}, "username"),
        ({"bio": "x" * 2001}, "bio"),
        ({"description": "d" * 5001}, "description"),
    ],
)
def test_user_update_schema_rejects_invalid_values(bad_payload, expected_field):
    with pytest.raises(ValidationError) as exc_info:
        UserUpdateSchema().load(bad_payload)
    assert expected_field in exc_info.value.messages


@pytest.mark.parametrize(
    "dangerous_value",
    [
        "javascript:alert(1)",
        "  JaVaScRiPt:void(0)",
        "java\nscript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "vbscript:msgbox(1)",
        "https://example.com/" + ("a" * 250),
    ],
)
@pytest.mark.parametrize("platform", ["github", "linkedin", "instagram", "facebook", "youtube"])
def test_sosmed_schema_blocks_dangerous_schemes_and_overlength(platform, dangerous_value):
    with pytest.raises(ValidationError) as exc_info:
        SosmedSchema().load({platform: dangerous_value})
    assert platform in exc_info.value.messages


def test_user_output_schemas_serialize_hashed_id_description_and_omit_password():
    mini_app = _make_mini_app()
    fake_sosmed = SimpleNamespace(
        github="https://github.com/b03",
        linkedin="b03-lab",
        instagram=None,
        facebook=None,
        youtube=None,
    )
    fake_user = SimpleNamespace(
        id=42,
        name="Budi Santoso",
        username="budi_s",
        email="budi@example.test",
        generation=2024,
        bio="Short bio",
        deskripsi="Full deskripsi text",
        role="user",
        position="Coordinator",
        avatar_url="42_abc.png",
        display_url="42_disp.webp",
        password="scrypt:hashed_secret_password",
        sosmed=fake_sosmed,
    )

    with mini_app.app_context():
        list_dumped = UserListSchema().dump(fake_user)
        admin_list_dumped = UserAdminListSchema().dump(fake_user)
        detail_dumped = UserDetailSchema().dump(fake_user)
        public_dumped = UserDetailPublicSchema().dump(fake_user)

        for payload in (list_dumped, admin_list_dumped, detail_dumped, public_dumped):
            assert decode_id(payload["hashed_id"]) == 42
            assert "id" not in payload
            assert "password" not in payload

    assert list_dumped["position"] == "Coordinator"
    assert admin_list_dumped["role"] == "user"
    assert detail_dumped["description"] == "Full deskripsi text"
    assert detail_dumped["role"] == "user"
    assert detail_dumped["sosmed"]["github"] == "https://github.com/b03"
    assert public_dumped["description"] == "Full deskripsi text"
    assert public_dumped["email"] == "budi@example.test"
    assert "role" not in public_dumped


def test_user_output_schemas_handle_dict_and_missing_id():
    dumped = UserListSchema().dump({"name": "No ID Dict", "generation": 2025})
    assert dumped["hashed_id"] is None
    assert dumped["name"] == "No ID Dict"


def test_admin_user_update_schema_validates_generation_and_excludes_unknown():
    loaded = AdminUserUpdateSchema().load(
        {"name": "Updated", "generation": 2023, "avatar_url": "disp.png", "role": "superuser"}
    )
    assert loaded == {"name": "Updated", "generation": 2023, "avatar_url": "disp.png"}

    with pytest.raises(ValidationError) as exc_info:
        AdminUserUpdateSchema().load({"generation": 0, "email": "bad"})
    assert "generation" in exc_info.value.messages
    assert "email" in exc_info.value.messages
