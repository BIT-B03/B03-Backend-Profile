from marshmallow import EXCLUDE, ValidationError, fields, validate

from app.extensions import ma
from app.utils.id_hash import encode_id

_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:")


def _get_hashed_id(obj):
    raw_id = obj.get("id") if isinstance(obj, dict) else getattr(obj, "id", None)
    return encode_id(raw_id) if raw_id is not None else None


def _validate_non_blank(value: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError("Field tidak boleh kosong.")


def _validate_sosmed_value(value: str | None) -> None:
    if value is None or value == "":
        return
    if len(value) > 255:
        raise ValidationError("Tautan atau handle sosial media maksimal 255 karakter.")
    cleaned = "".join(ch for ch in value if ord(ch) >= 32).strip().lower()
    if cleaned.startswith(_DANGEROUS_SCHEMES):
        raise ValidationError("Skema URL tidak diizinkan.")


class UserListSchema(ma.Schema):
    hashed_id = fields.Function(_get_hashed_id)
    name = fields.String()
    generation = fields.Integer()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)


class SosmedSchema(ma.Schema):
    class Meta:
        unknown = EXCLUDE

    github = fields.String(allow_none=True, validate=_validate_sosmed_value)
    linkedin = fields.String(allow_none=True, validate=_validate_sosmed_value)
    instagram = fields.String(allow_none=True, validate=_validate_sosmed_value)
    facebook = fields.String(allow_none=True, validate=_validate_sosmed_value)
    youtube = fields.String(allow_none=True, validate=_validate_sosmed_value)


class UserDetailSchema(ma.Schema):
    hashed_id = fields.Function(_get_hashed_id)
    name = fields.String()
    username = fields.String()
    email = fields.Email()
    generation = fields.Integer()
    bio = fields.String(allow_none=True)
    description = fields.String(attribute="deskripsi", allow_none=True)
    role = fields.String()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)
    sosmed = ma.Nested(SosmedSchema, allow_none=True)


class UserDetailPublicSchema(ma.Schema):
    hashed_id = fields.Function(_get_hashed_id)
    name = fields.String()
    username = fields.String()
    email = fields.Email()  # deprecated: PII review — dipertahankan demi kompatibilitas frontend
    generation = fields.Integer()
    bio = fields.String(allow_none=True)
    description = fields.String(attribute="deskripsi", allow_none=True)
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)
    sosmed = ma.Nested(SosmedSchema, allow_none=True)


# Admin list schema (includes role)
class UserAdminListSchema(ma.Schema):
    hashed_id = fields.Function(_get_hashed_id)
    name = fields.String()
    generation = fields.Integer()
    position = fields.String(allow_none=True)
    avatar_url = fields.String(allow_none=True)
    display_url = fields.String(allow_none=True)
    role = fields.String()


class UserUpdateSchema(ma.Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.String(validate=[validate.Length(min=1, max=100), _validate_non_blank])
    username = fields.String(validate=[validate.Length(min=1, max=80), _validate_non_blank])
    email = fields.Email(validate=validate.Length(max=120))
    bio = fields.String(allow_none=True, validate=validate.Length(max=2000))
    description = fields.String(allow_none=True, validate=validate.Length(max=5000))
    sosmed = ma.Nested(SosmedSchema, allow_none=True)


class AdminUserUpdateSchema(ma.Schema):
    class Meta:
        unknown = EXCLUDE

    name = fields.String(validate=[validate.Length(min=1, max=100), _validate_non_blank])
    username = fields.String(validate=[validate.Length(min=1, max=80), _validate_non_blank])
    email = fields.Email(validate=validate.Length(max=120))
    generation = fields.Integer(validate=validate.Range(min=1))
    bio = fields.String(allow_none=True, validate=validate.Length(max=2000))
    description = fields.String(allow_none=True, validate=validate.Length(max=5000))
    avatar_url = fields.String(allow_none=True, validate=validate.Length(max=255))
