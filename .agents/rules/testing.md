---
description: Aturan arsitektur pengujian terisolasi, tata kelola dependensi, batasan layer, dan protokol pytest untuk B03-Backend-Profile (Flask Sync).
---

# Aturan & Arsitektur Pengujian — B03-Backend-Profile

Dokumen ini mendefinisikan standar direktori `tests/`, batasan dependensi antar lapisan (*layer-based testing*), tata kelola paket pengujian, serta aturan wajib agar seluruh suite pengujian berjalan cepat, deterministik, offline, dan terisolasi pada ekosistem **Flask 3.1.2 (Sync WSGI), SQLAlchemy 2.0, Marshmallow, Flask-JWT-Extended, Redis, dan Local File Storage**.

---

## 1. Tata Kelola Dependensi Pengujian (Strict Dependency Lock)

- **Penguncian Dependensi**: AI agent dan kontributor **dilarang** menambahkan, menginstal, atau mengimpor pustaka pengujian di luar daftar resmi di bawah ini tanpa persetujuan eksplisit pemilik proyek (dan pencatatan versi `==` di `requirements/req_dev.txt`).
- **Prosedur Rekomendasi**: Bila skenario uji membutuhkan pustaka di luar daftar resmi (mis. `factory-boy`, `mypy`, `freezegun`), paparkan analisis masalah, alasan teknis, dan opsi versi terlebih dahulu untuk disetujui sebelum menulis kode.
- **Daftar Dependensi Pengujian Resmi (`requirements/req_dev.txt`, mewarisi `requirements/req_base.txt`)**:
  - `pytest` — *test runner*, fixture manager, dan parametrisasi (`9.0.2`).
  - `pytest-mock` — fixture `mocker` (`MagicMock`, `patch`, `spy`) (`3.15.1`).
  - `fakeredis` — simulasi server Redis *in-memory* sinkron untuk token reset password, cooldown, sliding window rate limit, dan JWT blocklist.
  - `Faker` — generator data dinamis realistis di dalam *local function scope* untuk *positive tests* dan factories.
  - `pytest-cov` — pengukuran *line/branch code coverage* (target **>= 85%** per modul sprint).
  - `ruff` — *static analysis* & *security linting* (`ruff.toml`: rules `E`, `W`, `F`, `B`, `S`, `I`) (`0.17.6`).
  - Bawaan runtime: `Flask` / `Werkzeug` (`app.test_client()`), `Pillow` (generator byte gambar valid untuk uji upload), dan Python stdlib (`unittest.mock`, `io.BytesIO`, `tempfile`, `uuid`, `shutil`).

> **Catatan Stack**: Jangan memasang atau memakai pustaka async FastAPI (`pytest-asyncio`, `respx`, `httpx.AsyncClient` ASGI) pada codebase Flask sinkron ini.

---

## 2. Arsitektur Direktori `tests/` & Batasan Layer

```text
pytest.ini                      # Konfigurasi global runner Pytest di root proyek
tests/
├── factories/                  # Generator entitas DB & payload valid (local scope)
│   ├── user_factory.py         # Seeder User, Sosmed, Pelamar (Werkzeug password hash)
│   ├── project_factory.py      # Seeder Project, Contributor, ProjectPreview
│   └── kick_factory.py         # Seeder KickRequest & AppSetting
├── fixtures/                   # Environment states, DB savepoint, & mock providers
│   ├── mocks/
│   │   ├── mock_redis.py       # In-memory fakeredis.FakeRedis (reset token, cooldown, rate limit, JWT blocklist)
│   │   ├── mock_email.py       # Mock EmailService / smtplib (tanpa koneksi SMTP nyata)
│   │   └── mock_storage.py     # Redirect upload publik & privat (CV) ke tmp_path
│   ├── app.py                  # Test Flask app, test_client(), & JWT auth headers helper
│   └── database.py             # SQLite engine + Session Savepoint rollback interceptor
├── unit/                       # 0% DB, 0% Redis, 0% Disk, 0% Network
├── integration/                # Controllers/Utils + DB Savepoint + Mock Redis/Email/Storage
├── e2e_endpoints/              # Black-box HTTP via app.test_client() (Route -> DB -> JSON/File)
└── conftest.py                 # Global network blocker, disable APScheduler, & auto-load fixtures
```

### Aturan Batasan per Layer
1. **`tests/factories/`**:
   - Membangun instance model (`User`, `Pelamar`, `Project`, `Contributor`, `ProjectPreview`, `Sosmed`, `KickRequest`, `AppSetting`) dengan default yang valid serta menangani hierarki parent-child.
   - **Larangan**: Dilarang menulis `assert` di factory dan dilarang menjalankan `db.session.commit()` permanen di luar mekanisme savepoint pengujian.
2. **`tests/fixtures/`**:
   - Menyediakan test app, `test_client()`, isolasi transaksi DB, mock Redis/SMTP, dan isolasi folder upload `tmp_path`.
   - **Larangan**: Dilarang menaruh skenario uji bisnis atau `assert` fitur di dalam file fixture.
3. **`tests/unit/` (0% I/O)**:
   - Menguji validasi input/output **Marshmallow Schema** (`ProjectCreateSchema`, `UserUpdateSchema`, `KickCreateSchema`, `PelamarRetentionSchema`, dll.) dan fungsi utilitas murni (`encode_id`/`decode_id`, `token_key`, `safe_rate`, `get_contributor_users`, `get_position_flags`, `can_vote`, `_normalize_contributors`, `_build_email`, fungsi `rate_limit.py` dengan mock Redis).
   - **Larangan**: Dilarang membuka koneksi DB SQLite/SQLAlchemy, Redis nyata, filesystem permanen, atau HTTP client.
4. **`tests/integration/`**:
   - Menguji orkestrasi antar modul internal: alur controller + SQLAlchemy Savepoint + `MockRedis` + `MockEmail` + `tmp_path` storage (registrasi & konfirmasi/reject/cleanup `Pelamar`, voting `KickRequest`, transaksi upload atomik `Project`/`User`, `query_utils`, dan reset password).
   - **Larangan**: Dilarang memanggil server Redis/SMTP/API eksternal secara nyata atau menulis ke `static/uploads/` dan `app/static/uploads/cv/` asli.
5. **`tests/e2e_endpoints/` (Black-Box HTTP)**:
   - Mengirim request HTTP melalui `app.test_client()` untuk memverifikasi rantai penuh: `Blueprint Route -> JWT & RBAC/Position Decorators -> decode_id -> Controller -> Marshmallow -> DB -> JSON/File Response`.
   - Memvalidasi status code, header (`Content-Disposition`/mimetype CV & gambar), CORS, error scrubbing, serta enforcement otorisasi & IDOR.
   - **Larangan**: Dilarang memanipulasi atau mem-patch logika internal controller di tengah test E2E; biarkan request berjalan utuh dari luar ke dalam.

---

## 3. Aturan Krusial Pengujian (Aturan A–F)

### Aturan A: Larangan Mengubah `db.session.commit()` di Kode Produksi
- **Aturan**: Dilarang mengganti `db.session.commit()` menjadi `db.session.flush()` pada kode produksi (`app/controllers/`, `app/utils/kick_utils.py`, `app/utils/cleanup.py`) hanya agar test bisa melakukan rollback.
- **Mekanisme Standar**: Bungkus setiap test database dalam transaksi induk + *Savepoint* (`connection.begin_nested()`) dan event listener `after_transaction_end` pada `tests/fixtures/database.py`. Pemanggilan `db.session.commit()` di kode produksi hanya menutup savepoint, lalu seluruh perubahan di-rollback otomatis saat teardown test.

### Aturan B: Siklus Hidup Data Tiruan (Dynamic vs. Deterministic Data)
- **Negative & Security Tests**: Wajib memakai nilai **deterministik / hardcoded eksplisit** untuk menguji batas kesalahan (mis. password `< 6` atau `< 8` karakter, token reset invalid/expired, `id_hash` tampered, ekstensi file `.html`/`.svg`/`.exe`, path traversal `../`, role/position tidak sah).
- **Positive Tests**: Wajib menghasilkan nilai unik dinamis di dalam **local function scope** (lewat Factory dengan `Faker` / `uuid4().hex`).
- **Larangan Variabel Global**: Dilarang mendeklarasikan user, email, atau record tiruan sebagai variabel global di level modul test agar tidak memicu tabrakan `UniqueConstraint` (`username`, `email`, `AppSetting.key`).

### Aturan C: Integritas Relasi Data (Relational Integrity)
- **Hierarki Parent-Child**: Saat menguji `Project`, `Contributor`, `ProjectPreview`, `Sosmed`, atau `KickRequest`, entitas induk (`User` dan `Project`) wajib dibuat terlebih dahulu lewat Factory (dengan `PRAGMA foreign_keys=ON` aktif pada SQLite test engine).
- **Sinkronisasi State Mock**: Data pada komponen mock (mis. email/token SHA-256 di `MockRedis`, `hashed_id` via `encode_id(user.id)`, atau file fisik di `tmp_path`) wajib disinkronkan dengan ID aktual hasil Factory sebelum controller/endpoint dijalankan.

### Aturan D: Isolasi Auth & Context (Flask Native)
- Pengujian endpoint fitur bisnis (proyek, profil `/me`, admin member, kick request, statistik) **tidak boleh** bergantung pada panggilan HTTP `POST /api/auth/login` berulang-ulang di setiap test case.
- Gunakan fixture pembuat token JWT resmi (`create_access_token(identity=..., additional_claims={'role': ..., 'position': ...})` di dalam `app.app_context()`) untuk menyuntikkan header `Authorization: Bearer <token>` bagi tiap peran (`user`, `admin`, `superuser`, `Coordinator`, `Co-coordinator`, `Mentor`). Alur `/api/auth/login` diuji khusus pada suite test auth.

### Aturan E: Zero External Network & Side-Effect Isolation
- Seluruh suite test wajib lulus 100% dalam kondisi **offline**.
- `tests/conftest.py` wajib memasang blocker global terhadap koneksi keluar (`smtplib.SMTP`, `smtplib.SMTP_SSL`, `urllib.request.urlopen`, `http.client.HTTPConnection.connect`, `http.client.HTTPSConnection.connect`, plus `requests`/`httpx` bila terpasang) agar kegagalan muncul seketika bila ada kode yang mencoba menghubungi jaringan eksternal.
- **Isolasi Disk & Scheduler**: Mode test wajib menonaktifkan `APScheduler` otomatis dan mengarahkan semua operasi file (`static/uploads/*` dan `app/static/uploads/cv/`) ke `tmp_path` sehingga asset/database lokal repo tidak pernah tersentuh.

### Aturan F: Privacy, Data Leakage & Error Scrubbing Assertion
- Nilai sensitif (`password` plaintext, hash password DB, `SECRET_KEY`, `SUPERADMIN_PASSWORD`, traceback Python, atau detail SQL `str(ie.orig)`) **dilarang** bocor ke response JSON publik/error maupun log aplikasi.
- Pengujian integrasi/E2E pada modul auth, user public, upload, dan error handling wajib menyertakan asersi eksplisit bahwa kolom/detail sensitif tersebut tidak muncul di body response maupun rekaman log (`caplog`).

---

## 4. Aturan Pengujian Sinkron, File Upload & Context Flask

1. **Kewajiban Flask `test_client()`**: Dilarang menjalankan server live atau memanggil `localhost:5000` di dalam suite Pytest; seluruh request E2E wajib menggunakan `app.test_client()`.
2. **App Context Explicit**: Setiap pemanggilan helper Flask (`encode_id`, `decode_id`, `create_access_token`) atau query model langsung di test wajib berada di dalam `with app.app_context():`.
3. **Simulasi Multipart Upload**: Gunakan `io.BytesIO(bytes_konten)` berbentuk tuple `(BytesIO(...), "nama_file.ext")` dengan `content_type="multipart/form-data"` untuk menguji CV PDF, avatar, display, thumbnail, dan preview.
4. **Teardown Wajib**: Setiap akhir fungsi uji wajib membersihkan state mock (`mock_redis.flushall()`), menutup/membersihkan sesi DB (`db.session.remove()`), dan membiarkan `tmp_path` dibersihkan Pytest.
5. **Strict Warnings, Linting & Coverage Target**: `pytest.ini` wajib memakai `--strict-markers` dan menangkap warning kritis (`SAWarning`). Seluruh kode cakupan sprint serta folder `tests/` wajib lolos `ruff check` (`0` error/warning di `ruff.toml`) dan mencapai line coverage **>= 85%** pada modul cakupannya (diukur via `pytest-cov`), mengikuti peta sprint di `.docs/testing_sprint_plan.md`.
