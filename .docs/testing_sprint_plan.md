# Rencana Sprint Pengujian & Hardening — B03-Backend-Profile

Dokumen ini merupakan roadmap terstruktur (**Sprint 0 – Sprint 5**) untuk menyiapkan infrastruktur pengujian otomatis (*Pytest*), menguji seluruh algoritma, utilitas, skema validasi, controller, dan **46 endpoint API** (7 Blueprint) di **B03-Backend-Profile**, sekaligus memperbaiki bug dan celah keamanan secara bertahap (*Fix-as-you-test*) sambil menjaga kompatibilitas kontrak API frontend.

Referensi wajib:
- Aturan arsitektur & keamanan: [AGENTS.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/AGENTS.md)
- Aturan pengujian & batasan layer: [testing.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/.agents/rules/testing.md)
- Runbook fixture & perintah Pytest: [SKILL.md](file:///d:/BITB03/WEBPROFIL/B03-Backend-Profile/.agents/skills/flask-pytest-testing/SKILL.md)

---

## 1. Kesepakatan Arsitektur Pengujian

| Aspek | Keputusan |
|---|---|
| **Dependensi (`requirements/`)** | Dipisahkan terstruktur dalam `requirements/`: `req_base.txt` (library inti aplikasi ter-pin `==`), `req_production.txt` (`-r req_base.txt` + `gunicorn==23.0.0`), dan `req_dev.txt` (`-r req_base.txt` + **`pytest`**, **`pytest-mock`**, **`fakeredis`**, **`Faker`**, **`pytest-cov`**, **`ruff`**). Tanpa library async FastAPI (`pytest-asyncio`, `respx`). |
| **Strategi Pembagian Sprint** | **Hybrid Vertikal per Domain**: Sprint 0 (Pondasi), dilanjutkan Sprint 1–5 per domain bisnis yang masing-masing mencakup **Unit → Integration → E2E Endpoints + Hardening**. |
| **Pendekatan Bug & Keamanan** | **Fix-as-you-test**: bug fungsional & celah keamanan diperbaiki pada sprint domain terkait agar test memverifikasi kontrak aman sesuai `AGENTS.md`. |
| **Kompatibilitas Frontend** | **Backward-compatible**: pertahankan path URL, field JSON lama (`user_id`, `email` di `userPublic`, key `error`/`message` lama) yang berpotensi dikonsumsi frontend; tandai field sensitif sebagai *deprecated* untuk koordinasi frontend terpisah. |
| **Definition of Done (DoD) per Sprint** | 1) Line coverage **>= 85%** pada seluruh modul cakupan sprint (`pytest --cov=... --cov-report=term-missing`).<br>2) **100%** skenario *Happy Path*, *Negative/Edge Case*, dan *Security Case* lulus **offline** (*Zero External Network*).<br>3) **0 error** `ruff check` (`ruff.toml`) pada modul cakupan sprint + seluruh `tests/`.<br>4) Nol efek samping ke DB lokal (`instance/`) dan folder upload asli (`static/uploads/`, `app/static/uploads/`).<br>5) Seluruh item hardening sprint terverifikasi tanpa memutus kontrak frontend. |

---

## 2. Ringkasan Peta Sprint (Overview)

| Sprint | Fokus Domain | Lapisan Uji | Target Modul & Jumlah Endpoint |
|---|---|---|---|
| **Sprint 0** | Pondasi, `requirements/`, `Dockerfile`, Testability Hook, Fixtures, Mocks & Factories | Infra & Smoke | `requirements/req_*.txt`, `Dockerfile`, `.dockerignore`, `config.py`, `app/__init__.py`, `pytest.ini`, `tests/conftest.py`, `fixtures/`, `factories/` |
| **Sprint 1** | Core Security Utils & Authentication Flow | Unit + Integration + E2E | `id_hash.py`, `auth.py`, `rate_limit.py`, `email_service.py`, `auth_schema.py`, `auth_controller.py`, `auth_routes.py` (**7 endpoint**) |
| **Sprint 2** | User Profile, Sosmed, Public Directory & User Query Engine | Unit + Integration + E2E | `query_utils.py` (user), `user_schema.py`, `user_controller.py`, `user_routes.py` (**6 endpoint**) |
| **Sprint 3** | Project CRUD, Contributors, Previews & Atomic File Upload | Unit + Integration + E2E | `file_ops.py`, `project_helpers.py`, `query_utils.py` (project), `project_schema.py`, `project_controller.py`, `project_routes.py` (**11 endpoint**) |
| **Sprint 4** | Admin Pelamar, Members, Display, Settings & Cleanup | Unit + Integration + E2E | `pelamar_schema.py`, `setting_schema.py`, `cleanup.py`, `admin_controller.py`, `admin_routes.py` non-kick (**17 endpoint**) |
| **Sprint 5** | Kick Request Consensus Voting, Statistik Dashboard & Final Audit | Unit + Integration + E2E | `kick_utils.py`, `kick_schema.py`, `kick_controller.py`, `admin_routes.py` kick (**4 endpoint**), `statistik_utils.py`, `statistik_schema.py`, `statistik_controller.py`, `statistik_routes.py` (**1 endpoint**) |

**Total cakupan**: 10 modul `app/utils/`, 7 modul `app/schemas/`, 8 model `app/models/`, 6 `app/controllers/`, 5 file `app/routes/` (**46 endpoint** pada 7 Blueprint).

---`

## Sprint 0 — Persiapan Dependensi & Pondasi Pengujian

**Tujuan**: Menyiapkan lingkungan testing yang terisolasi, cepat, deterministik, offline 100%, serta memastikan `create_app()` dan `config.py` siap dijalankan oleh `pytest` tanpa menyentuh database lokal, Redis nyata, SMTP nyata, atau folder upload asli.

### 0.1 Persiapan Dependensi & Konfigurasi
- [x] Buat folder `requirements/` (`req_base.txt` dikurasi ke library inti aplikasi, `req_production.txt` + `gunicorn==23.0.0`, `req_dev.txt` + `pytest`, `pytest-mock`, `fakeredis`, `Faker`, `pytest-cov` ter-pin `==`, serta hapus `req.txt`/`req-dev.txt` lama di root) + multi-stage `Dockerfile` & `.dockerignore`.
- [x] Buat `pytest.ini` di root proyek (`testpaths = tests`, `addopts = -ra -q --strict-markers`, markers `unit`/`integration`/`e2e`, `filterwarnings = error::sqlalchemy.exc.SAWarning`).

### 0.2 Refactor Minimal untuk Testability (Kode Produksi)
- [x] **`config.py`**: Amankan pembentukan `SQLALCHEMY_DATABASE_URI` agar tidak crash saat `DB_FOLDER`/`DB_NAME` kosong (fallback aman untuk testing/CI) dan tambahkan `MAX_CONTENT_LENGTH` (mis. `10 * 1024 * 1024`).
- [x] **`app/__init__.py`**: Tambahkan parameter opsional `create_app(config_override: dict | None = None)`, terapkan `config_override` sebelum inisialisasi ekstensi, lewati auto-start `APScheduler` & koneksi `Redis.from_url` saat `app.config.get('TESTING')` bernilai `True`.
- [x] **`app/models/__init__.py`**: Export `AppSetting` agar seluruh tabel (termasuk `app_settings`) otomatis terbuat saat `db.create_all()` dan terdeteksi Alembic.

### 0.3 Struktur Direktori `tests/`, Fixtures, Mocks & Factories
- [x] **`tests/conftest.py`**:
  - Global network blocker (`autouse=True`) yang memblokir `smtplib.SMTP`, `smtplib.SMTP_SSL`, `urllib.request.urlopen`, `http.client.HTTPConnection.connect`, `http.client.HTTPSConnection.connect` (plus `requests`/`httpx` bila terpasang).
  - Auto-load fixture dari `tests/fixtures/`.
- [x] **`tests/fixtures/app.py`**:
  - Fixture `app` (`TESTING=True`, `SQLALCHEMY_DATABASE_URI="sqlite:///:memory:"`, `SECRET_KEY="test-secret-key-at-least-32-bytes"`, `EMAIL_SENDER="console"`, `SMTP_HOST=""`).
  - Fixture `client` (`app.test_client()`).
  - Helper JWT auth headers: `make_auth_headers(user)` dan `superuser_headers()` (Aturan D — tanpa login HTTP berulang).
- [x] **`tests/fixtures/database.py`**:
  - Fixture `db_session` berbasis SQLAlchemy 2.0 sync Savepoint (`join_transaction_mode="create_savepoint"` + `Session.get_bind` hook) + `PRAGMA foreign_keys=ON` untuk SQLite (Aturan A — tanpa mengubah `db.session.commit()` di kode produksi).
- [x] **`tests/fixtures/mocks/mock_redis.py`**:
  - Fixture `mock_redis` memakai `fakeredis.FakeRedis()`, diinjeksi ke `app.extensions.redis_client`, dan di-`flushall()` pada teardown.
- [x] **`tests/fixtures/mocks/mock_email.py`**:
  - Fixture `mock_email_service` menangkap email keluar ke list `outbox` tanpa koneksi SMTP.
- [x] **`tests/fixtures/mocks/mock_storage.py`**:
  - Fixture `isolated_storage` mengarahkan `file_ops._project_root`, `get_avatar_dir`, `get_display_dir`, `get_previews_dir`, `get_thumbnails_dir`, dan `app.static_folder` ke `tmp_path`.
- [x] **`tests/factories/`** (pakai `Faker` dalam *local function scope*, dilarang `assert` & commit permanen):
  - `user_factory.py`: `create_user(...)`, `create_sosmed(...)`, `create_pelamar(...)`
  - `project_factory.py`: `create_project(...)`, `create_contributor(...)`, `create_project_preview(...)`
  - `kick_factory.py`: `create_kick_request(...)`, `set_app_setting(...)`

### 0.4 Verifikasi DoD Sprint 0
- [x] Smoke test membuktikan: 1) `db_session` me-rollback data pasca `db.session.commit()`, 2) `PRAGMA foreign_keys=ON` menolak FK invalid, 3) panggilan `smtplib`/`requests` nyata ditolak network blocker, 4) upload test masuk ke `tmp_path` bukan folder repo.

---

## Sprint 1 — Core Security Utils, Schemas & Authentication Domain

**Fokus**: Seluruh algoritma kriptografi/signing ID, autentikasi JWT, dekorator RBAC/Position, rate limiting Redis, komposisi & pengiriman email, serta alur registrasi pelamar, login, logout, dan reset password.

### 1.1 Algoritma & Fungsi yang Diuji
| File | Algoritma / Fungsi / Schema |
|---|---|
| `app/utils/id_hash.py` | `_get_serializer`, `encode_id`, `decode_id` |
| `app/utils/auth.py` | `jwt_required_custom`, `role_required`, `position_required`, `role_and_position_required`, `role_or_position_required`, `token_key` |
| `app/utils/rate_limit.py` | `_sha256`, `email_key_id`, `ip_key_id`, `get_client_ip`, `acquire_cooldown`, `allow_window` |
| `app/utils/email_service.py` | `_brand_name`, `_support_email`, `_build_email`, `compose_reset_password_email`, `compose_application_accepted_email`, `compose_application_rejected_email`, `ConsoleEmailService`, `SMTPEmailService`, `get_email_service` |
| `app/schemas/auth_schema.py` | `RegisterResponseSchema`, `LogoutResponseSchema`, `LoginResponseSchema`, `ForgotPasswordResponseSchema`, `VerifyTokenResponseSchema`, `ResetPasswordResponseSchema` |
| `app/controllers/auth_controller.py` & `app/routes/auth_routes.py` | `register_controller` (`POST /api/auth/register`), `login_controller` (`POST /api/auth/login`), `logout_controller` (`POST /api/auth/logout`), `_generate_secure_token`, `_build_reset_link`, `forgot_password_controller` (`POST /api/auth/forgot-password`), `verify_reset_token_controller` (`GET /api/auth/verify-reset-token`), `reset_password_controller` (`POST /api/auth/reset-password`), `preview_email_controller` (`GET /api/auth/debug/email-preview`) |

### 1.2 Skenario Pengujian per Layer
- [x] **Unit (`tests/unit/test_id_hash.py`, `test_auth_utils.py`, `test_rate_limit.py`, `test_email_service.py`, `test_auth_schemas.py`)**:
  - `encode_id`/`decode_id`: round-trip integer valid; tampered signature & non-numeric payload lempar `ValueError`.
  - `token_key`: deterministik SHA-256 hex dengan prefix `reset_password_token:`.
  - `email_key_id` & `ip_key_id`: normalisasi case/whitespace (`User@Mail.COM ` == `user@mail.com`).
  - `acquire_cooldown` & `allow_window` (via `fakeredis`): cooldown blokir sebelum TTL habis, sliding window blokir di request ke-`limit+1`, serta perilaku saat Redis error.
  - `_build_email` & `compose_*`: memverifikasi output `(text, html)`, TTL menit pada email reset, serta **HTML escaping** terhadap input `<script>` / `<img onerror=...>` pada `greeting_name`, `reason`, `cta_url`.
  - `get_email_service`: pemilihan `ConsoleEmailService` vs `SMTPEmailService`; `SMTPEmailService` gagal aman jika host/port kosong (mock `smtplib`).
- [x] **Integration (`tests/integration/test_auth_flow.py`)**:
  - Registrasi pelamar: validasi `default_generation` dari `AppSetting`, tolak field `generation` dari user, cek duplikat username/email di tabel `Pelamar` dan `User`, validasi header `%PDF-` + ekstensi `.pdf`, simpan hanya **basename** di `Pelamar.cv_file`, rollback DB + hapus file CV jika commit gagal.
  - Login user biasa & superuser: password hash check, `hmac.compare_digest` untuk superadmin, JWT claims (`role`, `position`, `jti`).
  - Logout + JWT Blocklist: token `jti` masuk blocklist `fakeredis` dengan TTL sisa token, request selanjutnya dengan token tersebut ditolak `401`.
  - Siklus Reset Password penuh: `forgot-password` (anti-enumeration 200 untuk email terdaftar & tidak terdaftar) → token SHA-256 tersimpan di Redis → `verify-reset-token` (`valid: True`) → `reset-password` update hash password & hapus token atomik → replay token yang sama ditolak `400`.
- [x] **E2E (`tests/e2e_endpoints/test_auth_endpoints.py`)**:
  - Seluruh 7 endpoint `/api/auth/*`: status code (`200`/`201`/`400`/`401`/`404`/`429`), rate limit `429` pada `forgot-password` (cooldown, per-IP, per-email, daily) dan `login`/`register`/`reset-password`, proteksi `/debug/email-preview` mengembalikan `404` saat non-debug.
  - Asersi **Aturan F**: tidak ada `password`, `SECRET_KEY`, `str(e)`, atau traceback bocor pada response maupun `caplog`.

### 1.3 Fix-as-you-test Hardening (Sprint 1)
- [x] Validasi magic bytes `%PDF-` pada upload CV & simpan `basename` (bukan full path OS) ke `Pelamar.cv_file`, serta hapus file jika `db.session.commit()` gagal.
- [x] Gunakan `hmac.compare_digest` untuk perbandingan kredensial superadmin (`SUPERADMIN_USERNAME`/`SUPERADMIN_PASSWORD`).
- [x] Implementasikan JWT revocation blocklist di Redis (`@jwt.token_in_blocklist_loader`) pada `logout_controller`.
- [x] Escape HTML (`html.escape(..., quote=True)`) pada semua parameter dinamis di `app/utils/email_service.py`.
- [x] Hilangkan kebocoran `str(e)` pada response `401`/`500` di `app/utils/auth.py` & `app/controllers/auth_controller.py`; log via `current_app.logger.exception(...)`.
- [x] Tambahkan rate limit Redis pada `/login`, `/register`, `/verify-reset-token`, `/reset-password`; perketat `get_client_ip` agar tidak rentan spoofing `X-Forwarded-For` mentah via `ProxyFix`.
- [x] Guard `SECRET_KEY` lemah di produksi (non-debug/non-testing, minimal 32 karakter).
- [x] **Catatan Backward Compatibility**: Pertahankan field `user_id` di `LoginResponseSchema`/`RegisterResponseSchema` & key respons lama agar frontend tetap kompatibel (beri catatan *deprecated* di kode).

---

## Sprint 2 — User Profile, Sosmed, Public Directory & User Query Engine

**Fokus**: Algoritma pencarian/filtering/sorting/pagination user, agregasi jumlah per generasi, profil user terotentikasi (`/me`), upload avatar atomik, manajemen `Sosmed`, dan endpoint direktori member publik.

### 2.1 Algoritma & Fungsi yang Diuji
| File | Algoritma / Fungsi / Schema |
|---|---|
| `app/utils/query_utils.py` | `build_filtered_user_query`, `query_user_list` (Mentor-first sorting + pagination), `query_user_list_with_meta` (agregasi `generations` + `meta`) |
| `app/schemas/user_schema.py` | `UserListSchema`, `SosmedSchema`, `UserDetailSchema`, `UserDetailPublicSchema`, `UserAdminListSchema`, `UserUpdateSchema`, `AdminUserUpdateSchema` |
| `app/controllers/user_controller.py` & `app/routes/user_routes.py` | `get_avatar_dir`, `get_display_dir`, `get_all_users_controller` (`GET /api/userPublic/users`), `get_user_detail_controller` (`GET /api/userPublic/users/<id_hash>`), `get_public_avatar` (`GET /api/userPublic/avatars/<filename>`), `get_public_display` (`GET /api/userPublic/display/<filename>`), `get_my_profile_controller` (`GET /api/user/me`), `update_my_profile_controller` (`PUT /api/user/me`) |

### 2.2 Skenario Pengujian per Layer
- [ ] **Unit (`tests/unit/test_user_schemas.py`)**:
  - `UserUpdateSchema(unknown=EXCLUDE)` menolak email invalid dan membuang field sensitif (`role`, `position`, `generation`, `password`, `id`) agar tidak terjadi mass-assignment.
  - `UserListSchema`, `UserDetailSchema`, `UserDetailPublicSchema`: serialisasi `hashed_id`, nested `SosmedSchema`, dan tidak pernah mengekspos `password`.
- [ ] **Integration (`tests/integration/test_user_query_and_profile.py`)**:
  - `build_filtered_user_query`: search case-insensitive (`ilike` pada `name`/`username`/`email`), filter `generation` (tolak non-integer dengan `ValueError`), filter `position`.
  - `query_user_list` & `query_user_list_with_meta`: urutan **Mentor selalu tampil pertama** (`mentor_first`), diikuti `generation` & `name` (`generation_name`) atau `id.desc()`, pagination (`limit`, `page`, `offset`), penolakan `limit <= 0`, `page <= 0`, `offset < 0`, pembatasan **`MAX_LIMIT`**, serta akurasi agregasi `meta.generations`.
  - `update_my_profile_controller`: mapping `description` → `User.deskripsi`, pembuatan & update relasi `Sosmed` (dict JSON maupun string JSON dari multipart form), upload avatar baru (validasi gambar Pillow + ekstensi), hapus avatar lama **hanya setelah commit sukses**, rollback DB & hapus file baru jika commit gagal (mis. duplikat email/username).
- [ ] **E2E (`tests/e2e_endpoints/test_user_endpoints.py`)**:
  - `GET /api/userPublic/users`: daftar publik + filter + pagination + meta.
  - `GET /api/userPublic/users/<id_hash>`: valid `200`, tampered `id_hash` → `400`, user tidak ada → `404`.
  - `GET /api/userPublic/avatars/<filename>` & `/display/<filename>`: serving file valid `200`, file tidak ada `404`, percobaan path traversal `../../config.py` ditolak (`400`/`404`).
  - `GET /api/user/me` & `PUT /api/user/me`: tanpa token `401`, superuser identity non-numeric ditangani aman tanpa `500`, update JSON & multipart avatar sukses `200`, mass-assignment `role=admin` diabaikan.

### 2.3 Fix-as-you-test Hardening (Sprint 2)
- [ ] Terapkan batas atas `MAX_LIMIT` (mis. `100`) di `app/utils/query_utils.py`.
- [ ] Validasi isi gambar avatar dengan Pillow (`Image.open().verify()`) — bukan hanya cek ekstensi — dan tolak `.svg`.
- [ ] Tangani `get_jwt_identity() == 'Superuser'` dengan aman pada `/api/user/me` (hindari query int mismatch) serta tangani `IntegrityError` duplikat `username`/`email` pada `update_my_profile_controller` menjadi `409` (bukan `500` dengan `str(e)`).
- [ ] Hilangkan kebocoran `str(e)` & raw integer `user_id` pada pesan error di `user_controller.py`.
- [ ] **Catatan Backward Compatibility**: Pertahankan field `email` pada `UserDetailPublicSchema` & mapping `description` ↔ `deskripsi` untuk frontend saat ini (beri catatan *deprecated/PII review*).

---

## Sprint 3 — Project Management, Contributors, Previews & Atomic File Upload Engine

**Fokus**: Seluruh helper file upload terpusat, helper kontributor, query proyek, skema proyek, dan 11 endpoint CRUD proyek + media publik/terotentikasi — termasuk penutupan celah IDOR `created_by` dan validasi file upload thumbnail/preview.

### 3.1 Algoritma & Fungsi yang Diuji
| File | Algoritma / Fungsi / Schema |
|---|---|
| `app/utils/file_ops.py` | `_normalize_contributors` (JSON string, comma-separated, list, single string, None), `_project_root`, `_save_upload`, `_resolve_static_abs`, `delete_files`, `save_preview_files`, `resolve_thumbnail_abs`, `resolve_preview_abs`, `parse_request_data` |
| `app/utils/project_helpers.py` | `get_contributor_users` (`include_creator=True/False`, deduplikasi creator & contributor) |
| `app/utils/query_utils.py` | `query_project_list` (search `title`/`description`/`short_description`, filter `status`, ordering, pagination), `query_project_list_with_meta` |
| `app/schemas/project_schema.py` | `ProjectCreateSchema`, `ProjectEditSchema`, `ContributorProjectListSchema`, `UserMiniSchema`, `ContributorProjectDetailSchema`, `ProjectPreviewSchema`, `ProjectListSchema`, `ProjectDetailSchema`, `ProjectRecentSchema` |
| `app/controllers/project_controller.py` & `app/routes/project_routes.py` | `get_previews_dir`, `get_thumbnails_dir`, `create_project_controller` (`POST /api/project/projects`), `manage_projects_controller` (`GET /api/projectPublic/projects` & `GET /api/project/projects`), `get_project_stats_controller` (`GET /api/projectPublic/projects/stats`), `get_project_by_id_controller` (`GET .../projects/<id_hash>`), `edit_project_controller` (`PUT /api/project/projects/<id_hash>`), `delete_project_controller` (`DELETE /api/project/projects/<id_hash>`), `get_invited_projects_controller` (`GET /api/project/projects/invited`), `get_public_project_previews` & `get_public_project_thumbnails` |

### 3.2 Skenario Pengujian per Layer
- [ ] **Unit (`tests/unit/test_file_ops.py`, `test_project_helpers.py`, `test_project_schemas.py`)**:
  - `_normalize_contributors`: input `None`, `'["a","b"]'`, `'a,b'`, `'a'`, `['a','b']`, input malformed.
  - `get_contributor_users`: deduplikasi bila creator juga masuk list `contributors`, `include_creator=False`, relasi kosong/None.
  - Validasi terpusat gambar di `file_ops`: terima `.png`/`.jpg`/`.jpeg`/`.webp` dengan byte gambar valid (dibuat via Pillow `Image.new` ke `BytesIO`), tolak `.html`/`.svg`/`.js`/`.exe` & file palsu ber-ekstensi `.png` tapi isi teks biasa.
  - `_resolve_static_abs` / `resolve_thumbnail_abs` / `resolve_preview_abs`: proteksi `realpath` + `commonpath` terhadap `../`.
  - `ProjectCreateSchema` & `ProjectEditSchema`: validasi `title` wajib, enum `status` (`on_progress`, `completed`), `unknown=EXCLUDE`.
- [ ] **Integration (`tests/integration/test_project_lifecycle.py`)**:
  - Create project dengan thumbnail + multiple `preview` files + `contributors` (`hashed_id`): file tersimpan di `tmp_path`, record `Project`, `Contributor`, `ProjectPreview` terbuat konsisten.
  - Create gagal di tengah (mis. contributor ID tidak ada / commit error): DB di-rollback dan seluruh `saved_files` baru dihapus dari disk (zero orphan file).
  - Edit project dengan `existing_previews` JSON + upload preview baru + ganti thumbnail: preview yang tidak ada di `existing_previews` dihapus dari DB & disk **hanya setelah commit sukses**; thumbnail lama dihapus setelah commit sukses; bila gagal, thumbnail/preview lama tetap utuh!
  - Delete project: cascade menghapus `Contributor`, `ProjectPreview`, serta file thumbnail & preview di disk.
  - `query_project_list_with_meta` & `get_invited_projects_controller`: proyek di mana user menjadi contributor namun bukan creator (`Project.created_by != user_id`).
- [ ] **E2E (`tests/e2e_endpoints/test_project_endpoints.py`)**:
  - Seluruh 11 endpoint `/api/project/*` & `/api/projectPublic/*`.
  - **Anti-IDOR**:
    - Role `user` mengirim `created_by` milik user lain saat `POST /api/project/projects` → ditolak (`403`) atau dipaksa memakai identitas JWT miliknya (tidak bisa spoofing creator lain).
    - Role `user` mengedit proyek milik user lain → `403`.
    - Role `user` pemilik proyek mencoba mengubah `created_by` ke user lain saat `PUT /api/project/projects/<id_hash>` → `403` / diblokir (hanya `admin`/`superuser` yang boleh memindah kepemilikan).
    - Role `user` menghapus proyek milik user lain → `403`; `admin`/`superuser` diizinkan `200`.
  - Penolakan field `'previews'` (harus `'preview'`), validasi `existing_previews` invalid JSON (`400`), upload `.html`/`.svg` ditolak (`400`), `GET /api/projectPublic/projects/stats` menghitung `total`, `progress`, `complete` akurat, serving `/thumbnails/<file>` & `/previews/<file>` anti-traversal.

### 3.3 Fix-as-you-test Hardening (Sprint 3)
- [ ] **Tutup IDOR `created_by`**: pada `create_project_controller`, untuk role `user` wajib paksa/verifikasi `creator_id == int(get_jwt_identity())` (bila payload mengirim `created_by` lain → `403`; bila kosong otomatis pakai JWT identity); pada `edit_project_controller`, hanya `admin`/`superuser` yang boleh mengubah `project.created_by`.
- [ ] **Validasi File Terpusat (`file_ops.py`)**: terapkan whitelist ekstensi `{'.png', '.jpg', '.jpeg', '.webp'}` + verifikasi isi gambar Pillow (`Image.open().verify()`) pada `_save_upload` (dipakai thumbnail, preview, avatar, display) + validasi `realpath`/`commonpath` di `_resolve_static_abs` & `delete_files`.
- [ ] Validasi enum `status` (`on_progress`, `completed`) di `ProjectCreateSchema` & `ProjectEditSchema` (`unknown=EXCLUDE`) dan perbaiki default kolom `Project.thumbnail` (`default=None`, bukan `default=False`).
- [ ] Perbaiki bug minor di `create_project_controller` (baris 127–136 yang menambahkan existing preview ke `saved_files`) & bersihkan kebocoran `str(e)` / raw integer `project_id` pada pesan error.

---

## Sprint 4 — Admin Management, Pelamar Lifecycle, Display, Settings & Cleanup

**Fokus**: Seluruh alur administrasi pelamar (list, detail, download CV privat, konfirmasi jadi member, tolak + email), manajemen member & hierarki admin/superuser, CRUD foto display, pengaturan aplikasi (`AppSetting`), serta cleanup otomatis/manual pelamar.

### 4.1 Algoritma & Fungsi yang Diuji
| File | Algoritma / Fungsi / Schema |
|---|---|
| `app/schemas/pelamar_schema.py` & `app/schemas/setting_schema.py` | `PelamarListSchema`, `PelamarRetentionSchema`, `DefaultGenerationSchema` |
| `app/utils/cleanup.py` | `cleanup_confirmed_applicants(days_to_keep, app)` (cutoff tanggal, filter `accepted`/`rejected`, verifikasi `realpath`/`commonpath`, whitelist ekstensi, hapus file & row DB, ringkasan error) |
| `app/models/setting_model.py` | `AppSetting.get(key, default)`, `AppSetting.set(key, value)` |
| `app/controllers/admin_controller.py` & `app/routes/admin_routes.py` | `list_pelamar_controller` (`GET /api/admin/pelamar`), `get_pelamar_detail_controller` (`GET /api/admin/pelamar/<id_hash>`), `get_pelamar_cv_controller` (`GET /api/admin/pelamar/<id_hash>/cv`), `confirm_pelamar_controller` (`PUT /api/admin/pelamar/confirm/<id_hash>`), `reject_pelamar_controller` (`PUT /api/admin/pelamar/reject/<id_hash>`), `cleanup_rejected_pelamar_controller` (`POST /api/admin/pelamar/cleanup`), `manage_members_controller` (`GET /api/admin/members`), `get_user_by_id_admin_controller` (`GET /api/admin/members/<id_hash>`), `update_members_controller` (`PUT /api/admin/updateMember/<id_hash>`), `create_user_display_controller` (`POST /api/admin/members/display/<id_hash>`), `update_user_display_controller` (`PUT /api/admin/members/display/<id_hash>`), `delete_user_display_controller` (`DELETE /api/admin/members/display/<id_hash>`), `get_pelamar_retention_controller` & `set_pelamar_retention_controller` (`GET`/`PUT /api/admin/settings/pelamar-retention`), `get_default_generation_controller` & `set_default_generation_controller` (`GET`/`PUT /api/admin/settings/default-generation`), `debug_run_cleanup` (`POST /api/admin/debug/run-cleanup`) |

### 4.2 Skenario Pengujian per Layer
- [ ] **Unit (`tests/unit/test_admin_schemas_and_normalizers.py`)**:
  - `PelamarRetentionSchema` (`days > 0`, tolak `<= 0` & non-integer) dan `DefaultGenerationSchema` (`generation > 0`).
  - Normalisasi role (`ROLE_ALLOWED`) dan position (`POSITION_NORMALIZE_MAP`: `pembimbing` → `Mentor`, `kordinator`/`koordinator` → `Coordinator`, `co coordinator` → `Co-coordinator`, `member` → `Members`, input invalid → `None`).
- [ ] **Integration (`tests/integration/test_admin_pelamar_and_cleanup.py`, `test_admin_members_and_display.py`)**:
  - `confirm_pelamar_controller`: memindahkan pelamar ke tabel `users`, menghapus row `pelamar`, mengirim email accepted (verifikasi di `mock_email_service.outbox`), menolak `400` jika sudah `accepted`, menangani `IntegrityError` (`409`) tanpa bocorkan `ie.orig`.
  - `reject_pelamar_controller`: ubah status ke `rejected`, kirim email rejected.
  - `cleanup_confirmed_applicants` & `cleanup_rejected_pelamar_controller`: hanya menghapus pelamar `accepted`/`rejected` yang lebih tua dari cutoff (`created_at < cutoff`), mempertahankan pelamar `pending` dan yang masih dalam masa retensi, menghapus file CV di `tmp_path`, serta menolak path traversal di `cv_file` (`../../secret.pdf`).
  - `get_pelamar_cv_controller`: menyajikan PDF valid dari `app.static_folder/uploads/cv/<basename>` dengan `realpath`/`commonpath` guard; menolak jika path keluar dari folder CV.
  - `update_members_controller`:
    - `superuser` bisa ubah profil + role + position member, tapi tidak bisa ubah role `superuser` lain (`403`).
    - `admin` hanya bisa ubah `role`, `position`, `generation` pada non-superuser; ditolak `403` saat menyentuh `superuser` atau menaikkan role menjadi `superuser`; ditolak `400` bila tidak ada perubahan valid.
  - CRUD display (`create`/`update`/`delete`): `409` jika create saat sudah ada display, validasi Pillow, hapus file lama hanya pasca commit, rollback + hapus file baru bila gagal.
- [ ] **E2E (`tests/e2e_endpoints/test_admin_endpoints.py`)**:
  - Seluruh 17 endpoint admin non-kick: proteksi RBAC (`user` → `403`, tanpa token → `401`, `admin`/`superuser` → diizinkan).
  - Sorting allowlist pada `GET /api/admin/pelamar?sort_by=name|generation|created_at&order=asc|desc` (kolom tak dikenal diabaikan aman).
  - `POST /api/admin/debug/run-cleanup`: ditolak `404` di luar mode debug/development.
  - `GET /api/admin/members`: memastikan akun `superuser` tersaring keluar (`User.role != 'superuser'`).

### 4.3 Fix-as-you-test Hardening (Sprint 4)
- [ ] **Anti Path Traversal CV**: di `get_pelamar_cv_controller`, selalu ambil `os.path.basename(pelamar.cv_file)` dan verifikasi `os.path.realpath()` + `os.path.commonpath([abs_cv, abs_cv_dir]) == abs_cv_dir` sebelum `send_file`.
- [ ] Validasi rentang positif (`validate.Range(min=1)`) pada `PelamarRetentionSchema.days` dan `DefaultGenerationSchema.generation`, serta `unknown=EXCLUDE`.
- [ ] Hapus file CV fisik saat `cleanup_rejected_pelamar_controller` menghapus row `Pelamar` (saat ini hanya menghapus row DB, berpotensi meninggalkan file CV orphan!).
- [ ] Guard `/api/admin/debug/run-cleanup` agar hanya aktif saat `current_app.debug` (mengembalikan `404` di produksi).
- [ ] Validasi isi gambar Pillow pada `create_user_display_controller` & `update_user_display_controller` (hapus `.gif` jika mengikuti whitelist ketat atau konsistenkan di `file_ops.py`).
- [ ] Hilangkan kebocoran `str(ie.orig)` dan `str(e)` di seluruh `admin_controller.py`, serta hapus duplikasi import `PelamarRetentionSchema`.

---

## Sprint 5 — Kick Request Voting Consensus, Dashboard Statistik & Final Regression Audit

**Fokus**: Algoritma konsensus voting kick member (`KickRequest`), perbaikan bug case-sensitivity `'Co-coordinator'`, eliminasi N+1 query pada daftar kick request, algoritma agregasi statistik dashboard (`/api/statistik/me`), serta audit coverage & regresi menyeluruh.

### 5.1 Algoritma & Fungsi yang Diuji
| File | Algoritma / Fungsi / Schema |
|---|---|
| `app/utils/kick_utils.py` | `get_position_flags`, `can_vote`, `_count_votes`, `finalize_kick_decision` (aturan quorum 3 vote, threshold `>= 2` approve hapus user + cascade `Contributor` & `Sosmed`, `>= 2` reject pertahankan user, proteksi `superuser`) |
| `app/schemas/kick_schema.py` | `KickRequestSchema`, `KickCreateSchema`, `KickRequestListSchema` |
| `app/controllers/kick_controller.py` & `app/routes/admin_routes.py` | `create_kick_request_controller` (`POST /api/admin/kick-requests/<id_hash>`), `list_pending_kick_requests_controller` (`GET /api/admin/kick-requests`), `approve_kick_request_controller` (`PUT /api/admin/kick-requests/approve/<id_hash>`), `reject_kick_request_controller` (`PUT /api/admin/kick-requests/reject/<id_hash>`) |
| `app/utils/statistik_utils.py` | `safe_rate(completed, total)` (pembagian nol, pembulatan 2 desimal, input `None`/negatif) |
| `app/schemas/statistik_schema.py` | `StatsBlockSchema`, `DashboardStatsSchema` |
| `app/controllers/statistik_controller.py` & `app/routes/statistik_routes.py` | `get_my_dashboard_stats_controller` (`GET /api/statistik/me`) |

### 5.2 Skenario Pengujian per Layer
- [ ] **Unit (`tests/unit/test_kick_utils.py`, `test_statistik_utils.py`, `test_kick_and_statistik_schemas.py`)**:
  - `get_position_flags`: tepat mengenali `'Mentor'`, `'Coordinator'`, `'Co-coordinator'` (dengan strip whitespace), menolak `'Members'`/`None`.
  - `can_vote`: matriks kombinasi `role` x `position`.
  - `_count_votes`: JSON list valid, string kosong, `None`, JSON rusak.
  - `safe_rate`: `(0, 0) -> 0.0`, `(1, 3) -> 33.33`, `(3, 3) -> 100.0`, `(None, None) -> 0.0`.
  - `KickCreateSchema`: wajib `reason`, ubah dari `unknown=INCLUDE` ke `unknown=EXCLUDE`.
- [ ] **Integration (`tests/integration/test_kick_voting.py`, `test_statistik_dashboard.py`)**:
  - Pembuatan kick request: tolak target tidak ada (`404`), tolak target `superuser` (`403`), tolak requester `superuser` (`403`), tolak self-kick (`400`), tolak duplikat pending untuk user sama (`409`).
  - Alur voting 3 suara:
    - Vote ke-1 & ke-2: status tetap `'pending'`, `approval_count`/`reject_count` tercatat akurat.
    - Double-vote (approve lalu approve/reject lagi oleh voter sama): ditolak `400`.
    - Vote ke-3 dengan komposisi **2 approve + 1 reject** (atau 3 approve): status `'approved'`, target `User`, `Contributor`, dan `Sosmed` terhapus konsisten (serta proyek/avatar terkait tertangani aman).
    - Vote ke-3 dengan komposisi **2 reject + 1 approve** (atau 3 reject): status `'rejected'`, user tetap ada di DB.
    - Voting pada request yang sudah final (`approved`/`rejected`): ditolak `400`.
  - `list_pending_kick_requests_controller`: flag `mentor_approved`, `koordinator_approved`, `co_coordinator_approved`, dan `*_rejected` akurat tanpa N+1 query berlebihan.
  - `get_my_dashboard_stats_controller`:
    - Perhitungan terpisah `projects` (created_by == user), `contributors` (diundang & created_by != user), dan `overall` (`total`, `completed`, `on_progress`, `completion_rate`, `on_progress_rate`).
    - `recent_projects` maksimal 6 item terurut `created_at.desc()` mencakup proyek buatan sendiri maupun kontribusi, tanpa duplikasi.
    - Akun `Superuser` mengembalikan `403` dengan payload kosong terstruktur.
- [ ] **E2E (`tests/e2e_endpoints/test_kick_endpoints.py`, `test_statistik_endpoints.py`)**:
  - **Verifikasi Fix Bug Otorisasi `Co-coordinator`**: user dengan `role='user'` dan `position='Co-coordinator'` **diizinkan** mengakses `GET/POST/PUT /api/admin/kick-requests*` (sebelumnya `403` karena typo `'Co-Coordinator'`).
  - User dengan `role='user'` & `position='Members'` ditolak `403`.
  - `GET /api/statistik/me`: tanpa JWT `401`, user normal `200`, `superuser` `403`.

### 5.3 Fix-as-you-test Hardening (Sprint 5)
- [ ] **Fix Bug `'Co-Coordinator'` → `'Co-coordinator'`** di `app/routes/admin_routes.py` (baris 151, 158, 169, 180) dan definisikan konstanta Single Source of Truth untuk `ROLES`, `POSITIONS`, `PROJECT_STATUSES`.
- [ ] Ubah `KickCreateSchema` dari `unknown = INCLUDE` menjadi `unknown = EXCLUDE`.
- [ ] Optimasi `list_pending_kick_requests_controller` agar mengambil user terkait secara batch (`User.id.in_(...)` / `User.username.in_(...)`) untuk mencegah N+1 query.
- [ ] Hilangkan kebocoran `str(e)` di `kick_controller.py` dan `statistik_controller.py`.
- [ ] **Audit Akhir & Regresi Penuh**:
  - Jalankan seluruh suite: `.\env\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing`
  - Verifikasi coverage global & per modul `>= 85%`, semua test lulus 100% offline, dan `git status` bersih dari file upload/DB sampah.

---

## 3. Referensi Perintah Eksekusi per Sprint (PowerShell)

```powershell
# Install dependency testing (Sprint 0)
.\env\Scripts\pip.exe install -r requirements\req_dev.txt

# Jalankan seluruh suite + coverage
.\env\Scripts\python.exe -m pytest -v --cov=app --cov-report=term-missing

# Cek coverage & lint spesifik per sprint (gunakan --cov=app agar urutan import SQLAlchemy aman)
.\env\Scripts\ruff.exe check config.py server.py app/__init__.py app/extensions.py app/utils/id_hash.py app/utils/auth.py app/utils/rate_limit.py app/utils/email_service.py app/schemas/auth_schema.py app/controllers/auth_controller.py app/routes/auth_routes.py tests/
.\env\Scripts\python.exe -m pytest -k "auth or id_hash or rate_limit or email" --cov=app --cov-report=term-missing
```
