import io

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

from app.utils.file_ops import _safe_subdir, validate_image_file

pytestmark = pytest.mark.unit


def _make_image_storage(fmt: str, filename: str, *, mode: str = "RGB") -> FileStorage:
    buf = io.BytesIO()
    Image.new(mode, (8, 8), color=(30, 90, 150)).save(buf, format=fmt)
    buf.seek(0)
    return FileStorage(stream=buf, filename=filename)


@pytest.mark.parametrize(
    "fmt,filename,expected_ext",
    [
        ("PNG", "avatar.png", ".png"),
        ("PNG", "AVATAR.PNG", ".png"),
        ("JPEG", "photo.jpg", ".jpg"),
        ("JPEG", "photo.jpeg", ".jpeg"),
        ("WEBP", "pic.webp", ".webp"),
    ],
)
def test_validate_image_file_accepts_valid_allowed_formats_and_rewinds_stream(fmt, filename, expected_ext):
    storage = _make_image_storage(fmt, filename)

    ext = validate_image_file(storage)

    assert ext == expected_ext
    assert storage.stream.tell() == 0
    assert len(storage.stream.read()) > 0


@pytest.mark.parametrize(
    "bad_storage",
    [
        None,
        FileStorage(stream=io.BytesIO(b"123"), filename=""),
        FileStorage(stream=io.BytesIO(b"123"), filename="..."),
        FileStorage(stream=io.BytesIO(b"123"), filename="noextension"),
    ],
)
def test_validate_image_file_rejects_missing_or_invalid_filenames(bad_storage):
    with pytest.raises(ValueError):
        validate_image_file(bad_storage)


@pytest.mark.parametrize(
    "ext,fmt",
    [
        (".gif", "GIF"),
        (".bmp", "BMP"),
    ],
)
def test_validate_image_file_rejects_disallowed_image_extensions(ext, fmt):
    storage = _make_image_storage(fmt, f"anim{ext}")
    with pytest.raises(ValueError, match="Tipe file gambar tidak didukung"):
        validate_image_file(storage)


def test_validate_image_file_rejects_svg_html_and_spoofed_files():
    svg_file = FileStorage(stream=io.BytesIO(b"<svg><script>alert(1)</script></svg>"), filename="xss.svg")
    with pytest.raises(ValueError, match="Tipe file gambar tidak didukung"):
        validate_image_file(svg_file)

    html_as_png = FileStorage(stream=io.BytesIO(b"<html><script>alert(1)</script></html>"), filename="xss.png")
    with pytest.raises(ValueError, match="File gambar tidak valid"):
        validate_image_file(html_as_png)

    corrupted_png = FileStorage(stream=io.BytesIO(b"\x89PNG\r\n\x1a\ncorrupted-data"), filename="broken.png")
    with pytest.raises(ValueError, match="File gambar tidak valid"):
        validate_image_file(corrupted_png)

    gif_disguised_as_png = _make_image_storage("GIF", "fake.png")
    with pytest.raises(ValueError, match="Format isi gambar tidak didukung"):
        validate_image_file(gif_disguised_as_png)


@pytest.mark.parametrize("bad_subdir", ["", None, "../cv", "a/b", "a\\b", ".."])
def test_safe_subdir_rejects_traversal_and_invalid_names(bad_subdir):
    with pytest.raises(ValueError, match="Subdirektori upload tidak valid"):
        _safe_subdir(bad_subdir)
