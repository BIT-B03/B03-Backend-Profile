import contextlib
import json
import logging
import os
import uuid

from flask import current_app, has_app_context
from PIL import Image, UnidentifiedImageError
from werkzeug.utils import secure_filename

ALLOWED_IMAGE_EXTENSIONS = frozenset({".png", ".jpg", ".jpeg", ".webp"})
ALLOWED_IMAGE_FORMATS = frozenset({"PNG", "JPEG", "WEBP"})
_LOGGER = logging.getLogger("b03.file_ops")


def _normalize_contributors(value):
    if value is None:
        return []
    try:
        if isinstance(value, str):
            s = value.strip()
            if s.startswith("["):
                try:
                    parsed = json.loads(s)
                except (json.JSONDecodeError, TypeError, ValueError):
                    parsed = [c.strip() for c in s.strip("[]").split(",") if c.strip()]
            elif "," in s:
                parsed = [c.strip() for c in s.split(",") if c.strip()]
            else:
                parsed = [s]
        else:
            parsed = list(value)
        return [str(item) for item in parsed]
    except TypeError:
        logger = current_app.logger if has_app_context() else _LOGGER
        logger.warning("Failed to normalize non-iterable contributors value of type %s", type(value).__name__)
        return None


def _project_root():
    return os.path.abspath(os.path.join(current_app.root_path, ".."))


def _is_within_root(target_real: str, root_real: str) -> bool:
    try:
        return os.path.commonpath([target_real, root_real]) == root_real and target_real != root_real
    except ValueError:
        return False


def _safe_subdir(subdir: str) -> str:
    if not isinstance(subdir, str) or not subdir:
        raise ValueError("Subdirektori upload tidak valid.")
    if "/" in subdir or "\\" in subdir or ".." in subdir:
        raise ValueError("Subdirektori upload tidak valid.")
    clean = secure_filename(subdir)
    if not clean or clean != subdir:
        raise ValueError("Subdirektori upload tidak valid.")
    return clean


def validate_image_file(file_storage) -> str:
    """Validate allowed image extension and magic-byte integrity using Pillow."""
    if not file_storage or not getattr(file_storage, "filename", ""):
        raise ValueError("File gambar wajib dipilih.")

    raw_name = secure_filename(file_storage.filename)
    if not raw_name:
        raise ValueError("Nama file gambar tidak valid.")

    _, ext = os.path.splitext(raw_name)
    ext = ext.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValueError("Tipe file gambar tidak didukung. Hanya PNG, JPG, JPEG, atau WEBP.")

    stream = getattr(file_storage, "stream", None) or file_storage
    try:
        stream.seek(0)
        with Image.open(stream) as img:
            img_format = (img.format or "").upper()
            img.verify()
    except (UnidentifiedImageError, OSError, ValueError) as err:
        raise ValueError("File gambar tidak valid atau rusak.") from err
    finally:
        with contextlib.suppress(OSError, ValueError):
            stream.seek(0)

    if img_format not in ALLOWED_IMAGE_FORMATS:
        raise ValueError("Format isi gambar tidak didukung. Hanya PNG, JPG, JPEG, atau WEBP.")

    return ext


def _save_upload(subdir, prefix, file_storage, *, validate_image: bool = True):
    safe_subdir = _safe_subdir(subdir)
    project_root = _project_root()
    folder = os.path.join(project_root, "static", "uploads", safe_subdir)
    os.makedirs(folder, exist_ok=True)
    real_folder = os.path.realpath(folder)

    if validate_image:
        ext = validate_image_file(file_storage)
    else:
        raw = secure_filename(getattr(file_storage, "filename", "") or "")
        _, ext = os.path.splitext(raw)
        ext = ext.lower()

    safe_prefix = secure_filename(str(prefix)) or "file"
    uid = uuid.uuid4().hex
    filename = f"{safe_prefix}_{uid}{ext}"
    abs_path = os.path.join(folder, filename)
    real_abs = os.path.realpath(abs_path)
    if not _is_within_root(real_abs, real_folder):
        raise ValueError("Path upload tidak valid.")

    file_storage.save(abs_path)
    url_path = f"/static/uploads/{safe_subdir}/{filename}"
    return abs_path, url_path, filename


def _resolve_static_abs(url_path):
    if not isinstance(url_path, str) or not url_path.startswith("/static/uploads/"):
        return None
    project_root = _project_root()
    uploads_root = os.path.realpath(os.path.join(project_root, "static", "uploads"))
    target_real = os.path.realpath(os.path.join(project_root, url_path.lstrip("/")))
    if not _is_within_root(target_real, uploads_root):
        return None
    return target_real


def _allowed_upload_roots() -> list[str]:
    if not has_app_context():
        return []
    roots = [os.path.realpath(os.path.join(_project_root(), "static", "uploads"))]
    if current_app.static_folder:
        roots.append(os.path.realpath(os.path.join(current_app.static_folder, "uploads")))
    return roots


def delete_files(paths):
    """Best-effort deletion strictly confined to configured upload roots."""
    if not paths:
        return
    allowed_roots = _allowed_upload_roots()
    if not allowed_roots:
        return

    for path in paths:
        if not path or not isinstance(path, (str, os.PathLike)):
            continue
        try:
            target_real = os.path.realpath(path)
            if not any(_is_within_root(target_real, root) for root in allowed_roots):
                continue
            if os.path.isfile(target_real):
                os.remove(target_real)
        except OSError:
            current_app.logger.warning("Failed to delete upload file safely", exc_info=True)


def save_preview_files(project_id, preview_files):
    """Save incoming preview uploads and return (saved_paths, filenames)."""
    saved_paths = []
    created_filenames = []
    try:
        for pf in preview_files:
            if not getattr(pf, "filename", ""):
                continue
            abs_path, _url, filename = _save_upload("previews", project_id, pf)
            saved_paths.append(abs_path)
            created_filenames.append(filename)
    except Exception:
        delete_files(saved_paths)
        raise
    return saved_paths, created_filenames


def resolve_thumbnail_abs(value: str | None):
    """Resolve absolute path for a thumbnail stored as filename or URL."""
    if not value or not isinstance(value, str):
        return None
    if value.startswith("/static/uploads/"):
        return _resolve_static_abs(value)
    base = os.path.basename(value)
    return _resolve_static_abs(f"/static/uploads/thumbnails/{base}")


def resolve_preview_abs(filename: str | None):
    """Resolve absolute path for a preview filename or URL."""
    if not filename or not isinstance(filename, str):
        return None
    base = os.path.basename(filename)
    return _resolve_static_abs(f"/static/uploads/previews/{base}")


def parse_request_data(req):
    """Return JSON body or form data dict, normalized."""
    data = req.get_json(silent=True)
    if data is None:
        data = req.form.to_dict() or {}
    return data
