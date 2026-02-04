import os
import json
import uuid
from flask import current_app
from werkzeug.utils import secure_filename

def _normalize_contributors(value):
    if value is None:
        return []
    try:
        if isinstance(value, str):
            s = value.strip()
            if s.startswith('['):
                try:
                    parsed = json.loads(s)
                except Exception:
                    parsed = [c.strip() for c in s.strip('[]').split(',') if c.strip()]
            elif ',' in s:
                parsed = [c.strip() for c in s.split(',') if c.strip()]
            else:
                parsed = [s]
        else:
            parsed = list(value)
        # to ints
        result = []
        for item in parsed:
            result.append(int(item))
        return result
    except Exception:
        return None


def _project_root():
    return os.path.abspath(os.path.join(current_app.root_path, '..'))


def _save_upload(subdir, prefix, file_storage):
    project_root = _project_root()
    folder = os.path.join(project_root, 'static', 'uploads', subdir)
    os.makedirs(folder, exist_ok=True)
    raw = secure_filename(getattr(file_storage, 'filename', '') or '')
    _, ext = os.path.splitext(raw)
    ext = ext.lower()
    uid = uuid.uuid4().hex
    filename = f"{prefix}_{uid}{ext}"
    abs_path = os.path.join(folder, filename)
    file_storage.save(abs_path)
    url_path = f"/static/uploads/{subdir}/{filename}"
    return abs_path, url_path, filename


def _resolve_static_abs(url_path):
    if not isinstance(url_path, str) or not url_path.startswith('/static/uploads/'):
        return None
    project_root = _project_root()
    return os.path.join(project_root, url_path.lstrip('/'))


def delete_files(paths):
    """Best-effort deletion of files; ignores errors."""
    try:
        for p in paths:
            if p and os.path.exists(p):
                os.remove(p)
    except Exception:
        pass


def save_preview_files(project_id, preview_files):
    """Save incoming preview uploads and return (saved_paths, filenames)."""
    saved_paths = []
    created_filenames = []
    for pf in preview_files:
        if not getattr(pf, 'filename', ''):
            continue
        abs_path, _url, filename = _save_upload('previews', project_id, pf)
        saved_paths.append(abs_path)
        created_filenames.append(filename)
    return saved_paths, created_filenames


def resolve_thumbnail_abs(value: str | None):
    """Resolve absolute path for a thumbnail stored as filename or URL."""
    if not value or not isinstance(value, str):
        return None
    if value.startswith('/static/uploads/'):
        return _resolve_static_abs(value)
    base = os.path.basename(value)
    return _resolve_static_abs(f"/static/uploads/thumbnails/{base}")


def resolve_preview_abs(filename: str | None):
    """Resolve absolute path for a preview filename or URL."""
    if not filename or not isinstance(filename, str):
        return None
    base = os.path.basename(filename) if not filename.startswith('/static/uploads/') else os.path.basename(filename)
    return _resolve_static_abs(f"/static/uploads/previews/{base}")


def parse_request_data(req):
    """Return JSON body or form data dict, normalized."""
    data = req.get_json(silent=True)
    if data is None:
        data = req.form.to_dict() or {}
    return data
