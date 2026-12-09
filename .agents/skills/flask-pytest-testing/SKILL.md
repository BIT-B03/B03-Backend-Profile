---
name: flask-pytest-testing
description: >-
  Blueprint implementasi, pola fixture (SQLite Savepoint, MockRedis, MockEmail,
  tmp_path upload, JWT auth headers), template pytest.ini, matriks skenario
  pengujian, dan perintah PowerShell pytest untuk B03-Backend-Profile. Gunakan
  skill ini saat diminta menyiapkan, menulis, men-debug, atau menjalankan test
  otomatis di repository ini.
---

# Flask Pytest Testing Runbook — B03-Backend-Profile

Gunakan panduan ini bersama aturan di [testing.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/.agents/rules/testing.md), [AGENTS.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/AGENTS.md), dan peta sprint di [testing_sprint_plan.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/.docs/testing_sprint_plan.md) saat membangun atau menjalankan test suite.

Dependensi testing dikelola terpisah di `requirements/req_dev.txt` (`-r req_base.txt` + `pytest`, `pytest-mock`, `fakeredis`, `Faker`, `pytest-cov`, `ruff`).

---

## 1. Catatan Kesiapan Codebase Sebelum Menulis Fixture

Saat pertama kali menyiapkan suite `tests/`, perhatikan kondisi implementasi saat ini:
1. **`config.py`**: `SQLALCHEMY_DATABASE_URI` dibangun saat import dari `DB_FOLDER` & `DB_NAME`. Saat test/CI tanpa `.env` lengkap, set env var dummy atau sediakan dukungan `config_override` pada `create_app(config_override=None)` agar mode test langsung memakai `sqlite:///:memory:` / temp SQLite tanpa bergantung pada `.env`.
2. **`app/__init__.py`**: `create_app()` otomatis menginisialisasi `Redis.from_url(...)` dan menjalankan `scheduler.start()`. Di mode `app.config['TESTING'] == True`, lewati start `APScheduler` (atau patch `scheduler.start` & `scheduler.add_job` di fixture `app.py`) agar background job `cleanup_confirmed_applicants` tidak berjalan di tengah test.
3. **Path Upload Ganda**:
   - Publik (`avatars/`, `display/`, `thumbnails/`, `previews/`) memakai `_project_root()` di `app/utils/file_ops.py` dan `get_*_dir()` di `user_controller.py` & `project_controller.py`.
   - Privat (`cv/`) memakai `current_app.static_folder` di `auth_controller.py` & `admin_controller.py`.
   - Keduanya wajib diarahkan ke `tmp_path` di fixture `mock_storage.py`.

---

## 2. Critical Fixture Blueprints

### 2.1 SQLite Savepoint Isolation (`tests/fixtures/database.py`)
Aktifkan `PRAGMA foreign_keys=ON` agar constraint relasi diverifikasi nyata di SQLite, lalu bungkus tiap fungsi test dengan nested savepoint:

```python
import pytest
from sqlalchemy import event
from app.extensions import db as _db


@pytest.fixture(scope="function")
def db_session(app):
    with app.app_context():
        connection = _db.engine.connect()
        transaction = connection.begin()

        # Aktifkan FK di SQLite jika memakai sqlite
        if _db.engine.dialect.name == "sqlite":
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")

        _db.session.configure(bind=connection)
        nested = connection.begin_nested()

        @event.listens_for(_db.session, "after_transaction_end")
        def restart_savepoint(session, trans):
            if trans.nested and not trans._parent.nested:
                session.begin_nested()

        try:
            yield _db.session
        finally:
            event.remove(_db.session, "after_transaction_end", restart_savepoint)
            _db.session.remove()
            transaction.rollback()
            connection.close()
```

### 2.2 In-Memory Sync `fakeredis` (`tests/fixtures/mocks/mock_redis.py`)
Gunakan `fakeredis.FakeRedis()` (ter-pin di `requirements/req_dev.txt`) yang kompatibel 100% dengan `app/utils/rate_limit.py` (`set(nx, ex)`, `pipeline()`, `incr`, `expire`, `ttl`), `app/controllers/auth_controller.py` (`setex`, `get`, `delete`), dan JWT revocation blocklist:

```python
import fakeredis
import pytest
from app import extensions as ext


@pytest.fixture(scope="function")
def mock_redis(monkeypatch):
    client = fakeredis.FakeRedis()
    monkeypatch.setattr(ext, "redis_client", client)
    try:
        yield client
    finally:
        client.flushall()
```

### 2.3 Mock Email, Storage `tmp_path`, & Network Blocker (`conftest.py` / `mocks/`)
- **Mock Email (`mock_email.py`)**: Monkeypatch `get_email_service()` (di `auth_controller` dan `admin_controller`) dengan fake service yang menampung tuple `(kind, to, subject, text, html, reason)` dalam list `outbox` untuk di-assert di test integration/E2E.
- **Mock Storage (`mock_storage.py`)**: Monkeypatch `app.utils.file_ops._project_root`, `user_controller.get_avatar_dir`, `user_controller.get_display_dir`, `project_controller.get_previews_dir`, `project_controller.get_thumbnails_dir`, serta `app.static_folder` ke subdirektori di dalam `tmp_path`.
- **Global Network Blocker (`conftest.py`)**: Gunakan fixture `autouse=True` untuk mem-patch `smtplib.SMTP`, `smtplib.SMTP_SSL`, `urllib.request.urlopen`, `http.client.HTTPConnection.connect`, `http.client.HTTPSConnection.connect` (plus `requests`/`httpx` bila terpasang) agar melempar `RuntimeError("External network calls are forbidden in tests")`.

### 2.4 Flask App & JWT Auth Headers (`tests/fixtures/app.py`)
Buat helper fixture untuk menyuntikkan JWT valid sesuai role/position tanpa login berulang:
- `auth_headers(user)` → memakai `create_access_token(identity=str(user.id), additional_claims={"role": user.role, "position": user.position})`
- `superuser_headers()` → memakai `create_access_token(identity="Superuser", additional_claims={"role": "superuser"})`

---

## 3. Matriks Skenario Uji Wajib Domain `B03-Backend-Profile`

1. **Reset Password & Rate Limiting (Redis)**:
   - Token valid single-use: `forgot-password` → token hash SHA-256 tersimpan di `MockRedis` → `verify-reset-token` (`valid: True`) → `reset-password` sukses & token terhapus atomik → percobaan ulang token sama gagal `400`.
   - Anti-enumeration: email terdaftar vs tidak terdaftar sama-sama mengembalikan `200` generik pada `forgot-password`.
   - Cooldown & Window limits: request berulang melebihi `FP_EMAIL_COOLDOWN_SECONDS` / `FP_PER_IP_LIMIT` / `FP_PER_EMAIL_LIMIT` mengembalikan `429`.
2. **RBAC, Position Guard & Hierarki Admin**:
   - `user` biasa ditolak (`403`) pada `/api/admin/*`.
   - `admin` dilarang memodifikasi/menetapkan role `superuser` (`403`).
   - Endpoint `kick-requests` menguji posisi `Mentor`, `Coordinator`, `Co-coordinator`, dan penolakan `Members` (`403`).
   - Voting `KickRequest`: butuh 3 total vote; `>= 2` approve mengeksekusi penghapusan user (kecuali `superuser`); `>= 2` reject mempertahankan member; double-vote user sama ditolak `400`.
3. **Anti-IDOR, Path Traversal & Validasi Input/File**:
   - Non-admin dilarang membuat/mengedit proyek dengan `created_by` milik user lain.
   - `id_hash` tampered/invalid mengembalikan `400` di route layer.
   - Upload ekstensi terlarang/magic bytes invalid ditolak `400`, path traversal (`../`) ditolak, dan transaksi gagal me-rollback DB + menghapus `saved_files` baru tanpa menghapus file lama.
4. **Error & Data Leakage Scrubbing**:
   - Response publik (`/api/userPublic/*`, `/api/projectPublic/*`) tidak mengekspos `password` atau raw `id`.
   - Error `401`/`409`/`500` tidak membocorkan `str(e)`, traceback, atau `ie.orig`.

---

## 4. Standar Konfigurasi `pytest.ini` (Root Proyek)

```ini
[pytest]
minversion = 8.0
pythonpath = .
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -ra -q --strict-markers
markers =
    unit: fast isolated unit tests (0% DB/network/disk)
    integration: controller/service tests with SQLite savepoint & mocks
    e2e: full Flask test_client HTTP endpoint tests
filterwarnings =
    error::sqlalchemy.exc.SAWarning
```

---

## 5. Perintah Eksekusi Terminal (Windows PowerShell)

Selalu jalankan dari root `d:\BITB03\WEBPROFIL\B03-Backend-Profile` memakai interpreter `env\Scripts\python.exe`:

```powershell
# 1. Jalankan seluruh suite pengujian
.\env\Scripts\python.exe -m pytest -v

# 2. Jalankan Unit Test saja (0% DB/Network/Disk)
.\env\Scripts\python.exe -m pytest tests/unit/ -v

# 3. Jalankan Integration Test saja
.\env\Scripts\python.exe -m pytest tests/integration/ -v

# 4. Jalankan E2E Endpoints Test saja
.\env\Scripts\python.exe -m pytest tests/e2e_endpoints/ -v

# 5. Jalankan test spesifik berdasarkan keyword (mis. kick, reset, upload)
.\env\Scripts\python.exe -m pytest -k "reset" -v

# 6. Jalankan seluruh suite beserta laporan Code Coverage (target >= 85% per modul sprint)
.\env\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing -v

# 7. Jalankan static analysis & security linting (ruff.toml)
.\env\Scripts\ruff.exe check config.py server.py app/__init__.py app/extensions.py tests/
```
