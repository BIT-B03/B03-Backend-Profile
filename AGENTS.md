# AGENTS.md — B03-Backend-Profile

Panduan resmi arsitektur, tanggung jawab folder, konvensi penulisan kode, dan standar keamanan untuk backend **B03-Backend-Profile** (Flask REST API). Semua kontributor dan AI agent wajib mematuhi aturan ini saat membaca, menambah, atau memodifikasi kode.

---

## 1. Gambaran Umum & Tech Stack

- **Framework**: Python + Flask 3.1.2 (Application Factory `create_app()` di `app/__init__.py`, WSGI `application` di `server.py`).
- **Database & Migrasi**: SQLite (default via `config.py`), Flask-SQLAlchemy (SQLAlchemy 2.0), Flask-Migrate (Alembic).
- **Autentikasi & Otorisasi**: Flask-JWT-Extended (Bearer Token), Werkzeug password hashing, custom decorator di `app/utils/auth.py`.
- **Validasi & Serialisasi**: Flask-Marshmallow / Marshmallow (`app/schemas/`).
- **Keamanan & Infrastruktur**: `itsdangerous.URLSafeSerializer` (`app/utils/id_hash.py`), Redis (token reset password & rate limiting), Flask-CORS (`/api/*`), SMTP/Console email service, APScheduler (background cleanup).
- **Dependency & Container**: Dikelola di folder `requirements/`: `req_base.txt` (library inti aplikasi ter-pin `==`), `req_production.txt` (`-r req_base.txt` + `gunicorn==23.0.0`), dan `req_dev.txt` (`-r req_base.txt` + paket testing). Virtual environment lokal di `env/` (di-ignore git) dan multi-stage build di `Dockerfile`.

---

## 2. Pembagian Tanggung Jawab Folder

Arus dependensi **harus satu arah**: `routes` → `controllers` → (`models`, `schemas`, `utils`). Hindari circular import dan jangan melompati layer.

| Path | Tanggung Jawab | Aturan Batasan |
|---|---|---|
| `server.py` | WSGI entrypoint (`application = create_app()`). | Jangan menaruh route, logic, atau `debug=True` aktif di produksi. |
| `config.py` | Memuat `.env` dan menyimpan kelas `Config` (DB, JWT, Redis, SMTP, CORS, rate limit). | Semua rahasia/konfigurasi environment wajib lewat `os.getenv()`. Dilarang hardcode secret produksi. |
| `app/__init__.py` | Application Factory `create_app()`: init ekstensi, CORS, Redis, registrasi Blueprint `/api/*`, persiapan direktori, dan scheduler. | Jangan menaruh query DB atau business logic langsung di sini. |
| `app/extensions.py` | Deklarasi singleton ekstensi (`db`, `migrate`, `ma`, `jwt`, `scheduler`, `redis_client`). | Jangan meng-import model, controller, atau routes di file ini. |
| `app/routes/` | **HTTP Entry Layer (Tipis)**: definisi `Blueprint`, HTTP method, decorator auth/role/position, `decode_id(<id_hash>)`, dan delegasi ke controller. | **Dilarang** melakukan query SQLAlchemy, `db.session.commit()`, atau business logic di route. |
| `app/controllers/` | **Business Logic & Orchestration Layer**: parsing request, validasi schema, cek kepemilikan/otorisasi objek, query & transaksi DB, orkestrasi upload/hapus file, dan return `(jsonify(...), status_code)`. | Wajib `db.session.rollback()` + `delete_files(saved_files)` jika gagal; hapus file lama hanya **setelah** `commit()` sukses. |
| `app/models/` | **Persistence Layer**: definisi tabel SQLAlchemy (`db.Model`), enum, foreign key, relationship, cascade, dan helper model minimal. | Jangan import `request`, controller, atau routes. Setiap model baru **wajib** di-export di `app/models/__init__.py` agar terdeteksi Flask-Migrate/Alembic. |
| `app/schemas/` | **Validation & Serialization Layer**: Marshmallow `ma.Schema` untuk input (`load`/`validate`) dan output (`dump`), termasuk mapping `id` → `hashed_id`. | Dilarang mengekspos kolom `password` atau raw integer `id` pada schema output publik. |
| `app/utils/` | **Shared Helpers & Infra**: error handling & Request ID (`error_handler.py`), auth decorators (`auth.py`), ID signing (`id_hash.py`), upload & file ops (`file_ops.py`), query/pagination (`query_utils.py`), rate limit (`rate_limit.py`), email (`email_service.py`), cleanup (`cleanup.py`), dan helper domain. | Harus fokus satu tanggung jawab, reusable, dan **tidak boleh** meng-import dari `routes/` atau `controllers/`. |
| `static/uploads/` | Penyimpanan **media publik** di root proyek: `avatars/`, `display/`, `previews/`, `thumbnails/`. | Hanya untuk aset gambar publik. Dilarang menyimpan dokumen sensitif/privat di sini. |
| `app/static/uploads/` | Penyimpanan **dokumen privat** (`cv/`). Hanya disajikan lewat endpoint admin terotentikasi. | Jangan mencampur media publik ke sini. Selalu validasi path dengan `os.path.realpath` + `os.path.commonpath`. |
| `migrations/` & `instance/` | Skrip migrasi Alembic dan database SQLite lokal. | Perubahan skema DB wajib lewat Flask-Migrate; dilarang meng-commit file `.db`/`.sqlite3`. |

### Daftar Blueprint Terdaftar (`app/__init__.py`)
- `/api/auth` (`auth_bp`) — registrasi pelamar, login, logout, lupa/reset password.
- `/api/admin` (`admin_bp`) — manajemen pelamar, member, display foto, kick request voting, pengaturan aplikasi.
- `/api/user` (`user_bp`) — profil user login (`/me`).
- `/api/userPublic` (`user_public_bp`) — daftar/detail member publik dan serving avatar/display.
- `/api/project` (`project_bp`) — CRUD proyek terotentikasi & proyek undangan.
- `/api/projectPublic` (`project_public_bp`) — daftar/detail/statistik proyek publik dan serving thumbnail/preview.
- `/api/statistik` (`statistik_bp`) — statistik dashboard user login (`/me`).

---

## 3. Aturan Penulisan Kode (Coding Conventions)

### 3.1 Penamaan & Bahasa
- **Nama file**: `snake_case` sesuai layer: `<domain>_routes.py`, `<domain>_controller.py`, `<domain>_model.py`, `<domain>_schema.py`, `<domain>_utils.py`.
- **Blueprint**: `<domain>_bp` (terotentikasi) dan `<domain>_public_bp` (publik).
- **Fungsi controller**: `<aksi>_<entitas>_controller(...)` (mis. `create_project_controller`, `get_my_profile_controller`).
- **Class**: `PascalCase` — model tunggal (`User`, `Project`), schema berakhiran `Schema` (`ProjectDetailSchema`).
- **Helper privat**: awali underscore (`_save_upload`, `_build_email`).
- **Bahasa**:
  - Identifier kode, nama kolom baru, dan path URL baru gunakan **Bahasa Inggris** yang konsisten (pertahankan nama lama seperti `pelamar`, `sosmed`, `statistik`, `deskripsi` demi kompatibilitas frontend/DB yang sudah berjalan).
  - Pesan respons ke pengguna gunakan **Bahasa Indonesia** yang sopan, singkat, dan konsisten.

### 3.2 ID Obfuscation (`hashed_id`)
- Endpoint API **wajib** menerima dan mengembalikan `hashed_id` menggunakan `encode_id()` / `decode_id()` dari `app/utils/id_hash.py` — **jangan** mengekspos raw integer primary key `id` pada endpoint atau response baru.
- Dekode `<id_hash>` dilakukan di `app/routes/` lewat `decode_id_or_abort(<id_hash>)` (`app/utils/error_handler.py`) yang melempar `BadRequestError("Invalid or tampered ID")` (`400`) ke Global Error Handler.

### 3.3 Request, Validasi, & Format Response
- Gunakan `parse_request_data(request)` (`app/utils/file_ops.py`) untuk endpoint yang mendukung JSON dan `multipart/form-data`.
- Validasi payload input dengan Marshmallow Schema menggunakan `unknown=EXCLUDE` (atau `RAISE`). **Dilarang** menggunakan `unknown=INCLUDE`.
- Konsistensi format respons untuk fitur/refactor baru:
  - **List (paginated)**: `{"message": "...", "count": <int>, "data": [...], "meta": {"page": ..., "limit": ..., "total": ...}}`
  - **Single / Action**: `{"message": "...", "data": {...}}` (atau sertakan `"hashed_id"` untuk operasi create).
  - **Error**: `{"success": False, "message": "...", "request_id": "...", "detail": ...}` lewat `app/utils/error_handler.py` & Global Error Handler (lihat [.agents/rules/error_handling.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/.agents/rules/error_handling.md); hindari `try-except` berulang di controller dan pertahankan key `"error"` hanya bila disyaratkan kompatibilitas legacy).
- Jangan menaruh cek `if request.method != '...'` yang redundan di controller jika HTTP method sudah dibatasi di decorator `@bp.route(..., methods=[...])`.

### 3.4 Database, Query, & Manajemen File
- Gunakan `joinedload(...)` untuk relasi yang diserialisasi agar bebas **N+1 query** (dilarang melakukan `Model.query.get(...)` di dalam loop).
- Gunakan `app/utils/query_utils.py` untuk search, filter, dan pagination. Terapkan batas maksimum `limit` (mis. maks `100`) untuk mencegah query masif.
- Untuk kode baru, gunakan gaya SQLAlchemy 2.0 (`db.session.get(Model, id)`) menggantikan legacy `Model.query.get(id)`.
- Pola transaksi file upload wajib atomik:
  1. Validasi file & simpan ke disk sambil catat path di `saved_files`.
  2. Update record DB lalu `db.session.commit()`.
  3. **Hanya setelah commit sukses**, hapus file lama (`delete_files(old_files_to_delete)`).
  4. Di blok `except`: `db.session.rollback()` dan `delete_files(saved_files)`.

### 3.5 Kebersihan Kode & Dependency
- Jaga semua import di bagian atas file, tanpa duplikasi atau import tidak terpakai.
- Definisikan konstanta **Single Source of Truth** untuk enum `ROLES` (`'user'`, `'admin'`, `'superuser'`), `POSITIONS` (`'Mentor'`, `'Coordinator'`, `'Co-coordinator'`, `'Members'`), dan `PROJECT_STATUSES` (`'on_progress'`, `'completed'`) — jangan hardcode string enum berulang-ulang di routes/controllers.
- Setiap penambahan library wajib dicatat dengan versi spesifik (`==`) pada file yang sesuai di `requirements/` (`req_base.txt` untuk inti aplikasi, `req_production.txt` untuk runtime/WSGI produksi, `req_dev.txt` untuk testing/dev).

---

## 4. Aturan Keamanan (Security Guidelines)

> Bagian ini wajib dijadikan checklist pada setiap PR, fitur baru, dan proses hardening lanjutan.

### 4.1 Secrets & Konfigurasi Environment
- **Dilarang** menggunakan fallback secret lemah di produksi (`SECRET_KEY` tidak boleh memakai default `'super-secret-key'`). Wajib fail-fast jika `SECRET_KEY` kosong atau default saat bukan mode development/testing.
- **Dilarang** meng-commit `.env`, kredensial SMTP, `SUPERADMIN_PASSWORD`, kunci API, atau file database (`instance/`).
- Verifikasi kredensial superadmin **dilarang** memakai perbandingan string biasa (`==`); gunakan hash password (`check_password_hash`) atau minimal `hmac.compare_digest` untuk mencegah timing attack.

### 4.2 Autentikasi, Password, & JWT
- Password user/pelamar wajib di-hash menggunakan `werkzeug.security.generate_password_hash` dan diverifikasi dengan `check_password_hash`. Tidak boleh pernah menyimpan atau mencatat (log) password plaintext.
- Terapkan kebijakan password yang kuat pada registrasi dan reset password (target hardening: minimal 8 karakter, kombinasi huruf & angka/simbol).
- **Revokasi JWT (Logout & Perubahan Hak Akses)**: Token JWT yang sudah logout, atau milik user yang di-kick / diubah rolenya, harus dapat di-revoke menggunakan Redis blocklist (`jti` dengan TTL sisa masa berlaku token) melalui `@jwt.token_in_blocklist_loader`.
- Selalu validasi tipe `get_jwt_identity()` sebelum dikonversi ke `int` (mengingat akun `superuser` menggunakan identity string `'Superuser'`).

### 4.3 Otorisasi (RBAC, Position, & Anti-IDOR)
- Setiap endpoint non-publik **wajib** dilindungi `@jwt_required_custom` + decorator otorisasi yang sesuai (`@role_required`, `@position_required`, `@role_and_position_required`, `@role_or_position_required`).
- Pencocokan `role` dan `position` harus konsisten (perhatikan exact case enum DB: `'Co-coordinator'`, bukan `'Co-Coordinator'`, atau normalisasi case di decorator `app/utils/auth.py`).
- **Cegah IDOR / Privilege Escalation**:
  - Untuk role `user`, identitas pemilik/pembuat resource (`created_by`, `user_id`) **wajib diambil dari `get_jwt_identity()`**, **bukan** dari body request.
  - Non-admin **dilarang** mengubah kepemilikan (`created_by`) pada endpoint edit resource.
  - Pertahankan hierarki: `admin` tidak boleh memodifikasi, menaikkan role menjadi, atau membuat kick request terhadap `superuser`.
- **Minimasi Data Publik (PII)**: Endpoint publik (`/api/userPublic/*`, `/api/projectPublic/*`) tidak boleh mengekspos PII sensitif (seperti `email` pribadi, path file server, atau raw `id`) kecuali secara sadar dibutuhkan dan disetujui.

### 4.4 Validasi Input, Anti-Injection, & Mass Assignment
- Semua payload request wajib divalidasi lewat Marshmallow Schema (`unknown=EXCLUDE`/`RAISE`), termasuk validasi enum, tipe data, panjang teks, dan rentang angka (`days > 0`, `limit` dibatasi).
- **Dilarang** melakukan `setattr(obj, k, v)` dari dict mentah request tanpa allowlist eksplisit.
- **SQL Injection**: Selalu gunakan ORM SQLAlchemy berparameter. Untuk sorting dinamis (`sort_by`, `order`), wajib gunakan allowlist kolom yang ketat.
- **HTML / Email Injection**: Setiap nilai dinamis yang dimasukkan ke template HTML email (`app/utils/email_service.py` — `greeting_name`, `reason`, `cta_url`, `title`) **wajib** di-escape dengan `html.escape(..., quote=True)`.

### 4.5 Keamanan File Upload & Static Serving
- Tetapkan `MAX_CONTENT_LENGTH` di `config.py` (mis. `5 * 1024 * 1024` atau `10 * 1024 * 1024`) untuk mencegah serangan DoS berbasis upload besar.
- **Validasi File Terpusat** (wajib berlaku untuk avatar, display, thumbnail, preview, dan CV):
  - Whitelist ekstensi ketat: gambar hanya `{'.png', '.jpg', '.jpeg', '.webp'}` (hindari `.svg` karena rawan Stored XSS); CV hanya `{'.pdf'}`.
  - Validasi isi/magic bytes: gunakan Pillow (`Image.open().verify()`) untuk gambar dan cek header `%PDF-` untuk file PDF — jangan hanya mengandalkan ekstensi nama file.
  - Selalu buat nama file baru berbasis `uuid4().hex` + `secure_filename`.
- **Anti Path Traversal**:
  - Simpan **hanya nama file (`basename`)** di database (jangan pernah menyimpan absolute path OS seperti `C:\...` atau `/var/...`).
  - Sebelum membaca atau menghapus file dari disk, wajib verifikasi dengan `os.path.realpath()` dan `os.path.commonpath([target, base_dir]) == base_dir`.
- File sensitif (CV pelamar) wajib disimpan di direktori privat (`app/static/uploads/cv/`) dan hanya dapat diunduh lewat endpoint admin terotentikasi.

### 4.6 Rate Limiting, Anti-Enumeration, & Reset Password
- Pertahankan pola anti-enumeration di `/api/auth/forgot-password` (response 200 generik, rate limit dijalankan sebelum query DB) serta token reset berentropi tinggi (`secrets.token_urlsafe(64)`) yang disimpan sebagai hash SHA-256 di Redis dan bersifat sekali pakai (single-use).
- Terapkan rate limiting berbasis Redis pada seluruh endpoint autentikasi sensitif: `login`, `register`, `forgot-password`, `verify-reset-token`, dan `reset-password`.
- **Anti IP Spoofing**: Jangan membaca header `X-Forwarded-For` mentah secara langsung di `rate_limit.py` tanpa konfigurasi reverse proxy terpercaya (`werkzeug.middleware.proxy_fix.ProxyFix`).

### 4.7 Error Handling, Logging, CORS, & Debug Routes
- **Sentralisasi Error Handling & Request ID**: Pisahkan secara tegas respons klien (pesan aman, singkat, tanpa `str(e)`/traceback/`ie.orig`) dan server log terstruktur dengan **`request_id` yang sama** (`X-Request-ID`). Biarkan `AppError`, `ValidationError`, dan error tak terduga mengalir ke satu Global Error Handler terpusat (`register_error_handlers(app)` di `app/utils/error_handler.py`), dan **dilarang** menelan error diam-diam (`except ...: pass`). Panduan lengkap di [.agents/rules/error_handling.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/.agents/rules/error_handling.md).
- **Dilarang** mengekspor route debug (`/api/auth/debug/*`, `/api/admin/debug/*`) di lingkungan produksi. Registrasi route debug hanya boleh dilakukan secara kondisional saat mode development lokal.
- **CORS**: Produksi wajib menetapkan `FRONTEND_ORIGINS` secara eksplisit. Jangan menggunakan wildcard `"*"` (terlebih jika `CORS_SUPPORTS_CREDENTIALS=True`).
- **Security Headers**: Pastikan respons HTTP menyertakan header standar (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, dan `Strict-Transport-Security` di balik HTTPS).

### 4.8 Concurrency & Background Jobs
- Hindari menjalankan `APScheduler` secara otomatis di setiap worker proses WSGI pada deployment multi-worker (gunakan worker scheduler terpisah atau Redis distributed lock).
- Operasi sensitif multi-aktor (seperti voting `KickRequest` atau konfirmasi `Pelamar`) harus dijaga dari race condition dan double-execution.

---

## 5. Checklist Cepat Sebelum Commit / PR

- [ ] Tidak ada business logic/query DB di `app/routes/`.
- [ ] Model baru sudah di-export di `app/models/__init__.py` dan punya migrasi Alembic.
- [ ] Endpoint baru memakai `@jwt_required_custom` + role/position guard dan `hashed_id`.
- [ ] Input divalidasi Marshmallow Schema (`unknown=EXCLUDE`), tanpa risiko IDOR atau mass-assignment.
- [ ] File upload tervalidasi ekstensi + isi/magic bytes + batas ukuran, dan hanya menyimpan `basename` di DB.
- [ ] Tidak ada `str(e)` / traceback / raw SQL error / secret bocor di response, tidak ada silent failure (`except ...: pass`), dan error mengalir melalui `app/utils/error_handler.py`.
- [ ] Tidak ada route debug aktif untuk produksi dan `requirements/` (`req_base.txt` / `req_production.txt` / `req_dev.txt`) diperbarui bila ada dependency baru.

---

## 6. Ruang Pengembangan Aturan Lanjutan (Extensible)

> Tambahkan aturan domain, standar testing (`pytest`), CI/CD, logging/monitoring, atau SOP deployment Anda di bawah bagian ini.

- **Testing (`pytest`)**: Mengikuti aturan layer-based testing di `.agents/rules/testing.md`, runbook di skill `.agents/skills/flask-pytest-testing/SKILL.md`, dan roadmap sprint di `.docs/testing_sprint_plan.md` (dependensi testing & linting terpisah di `requirements/req_dev.txt`: `pytest`, `pytest-mock`, `fakeredis`, `Faker`, `pytest-cov`, `ruff`; konfigurasi lint di `ruff.toml`; isolasi `tests/{factories,fixtures,unit,integration,e2e_endpoints}`; Savepoint rollback tanpa mengubah `db.session.commit()`; Zero External Network; `tmp_path` upload isolation; target coverage >= 85% per modul sprint).
- **Deployment & WSGI**: Multi-stage `Dockerfile` (`base` -> `dev` / `production`) memakai `requirements/req_production.txt` + Gunicorn (`--workers 1 --threads 4` untuk SQLite & single scheduler; lengkapi `ProxyFix`, HTTPS, dan worker scheduler terpisah saat scale-out).
- **Audit Logging**: *(TBD — pencatatan aksi admin sensitif: confirm/reject pelamar, update role, kick member).*
