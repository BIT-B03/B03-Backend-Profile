Berikut adalah dokumen **`test_serenity_brief.md`** yang telah disusun berdasarkan hasil evaluasi menyeluruh, penyelarasan arsitektur dari `test_brief.md` lama ke ekosistem **FastAPI Async**, serta pemetaan kebutuhan domain **Serenity-AI**.

---

# `test_serenity_brief.md`

### Automated Testing Architecture & Guidelines — Serenity-AI (Pytest & FastAPI Async)

Dokumen ini mendefinisikan standar arsitektur direktori, pembagian lapisan pengujian (*layer-based testing*), aturan tata kelola dependensi, serta protokol pengujian asinkron untuk sistem backend **Serenity-AI**. Standar ini mengadaptasi disiplin pengujian terisolasi ke dalam arsitektur **Modular Monolith berbasis FastAPI, Pydantic v2, SQLAlchemy 2.0 (Async), PostgreSQL (RLS), Redis, dan Pipecat Voice Pipeline**.

---

#### 🔒 1. Tata Kelola Dependensi Pengujian (Dependency Governance Rules)

Untuk mencegah pembengkakan dependensi (*dependency bloat*), konflik *event loop*, dan celah ketidakpatuhan konfigurasi, berlaku aturan tata kelola berikut:

* **Aturan Penguncian Dependensi (Strict Dependency Lock):** Pengembang maupun asisten AI **dilarang keras** menambahkan, menginstal, atau mengimpor pustaka pengujian di luar daftar resmi di bawah ini tanpa persetujuan eksplisit dari pemilik proyek.
* **Prosedur Rekomendasi:** Apabila ditemukan skenario pengujian khusus yang tidak dapat ditangani oleh pustaka yang ada, wajib memaparkan analisis masalah, alasan teknis, dan opsi pustaka terlebih dahulu untuk disetujui sebelum menulis kode.
* **Kewajiban Memanfaatkan Pustaka Tersedia:** Seluruh pembuatan *mock*, *stub*, *fake data*, dan klien HTTP wajib memaksimalkan fitur bawaan Python (`unittest.mock`) serta daftar paket pengujian yang telah disahkan.



##### Daftar Dependensi Pengujian Resmi (`pyproject.toml` / Grup `test`)

| Paket | Peran & Lingkup Penggunaan |
| --- | --- |
| **`pytest`** | *Test runner* utama untuk mengeksekusi seluruh *suite* pengujian dan mengelola *fixtures*.

 |
| **`pytest-asyncio`** | Mengelola *event loop* asinkron secara otomatis (`asyncio_mode = auto`) untuk fungsi uji `async def`. |
| **`pytest-mock`** | Menyediakan fixture `mocker` sebagai pembungkus `unittest.mock` (`AsyncMock`, `MagicMock`, `patch`). |
| **`httpx`** | Menyediakan `AsyncClient` dan `ASGITransport` untuk simulasi request HTTP asinkron ke aplikasi FastAPI.

 |
| **`respx`** | Mengintersepsi dan memblokir pemanggilan jaringan keluar berbasis `httpx` guna menegakkan *Zero External Network Policy*.

 |
| **`faker`** | Menghasilkan data dinamis realistis (nama, email, teks acak) di dalam cakupan lokal fungsi uji.

 |
| **`polyfactory`** | Menghasilkan instans model Pydantic v2 dan entitas SQLAlchemy secara otomatis dengan nilai bawaan yang valid.

 |
| **`fakeredis[aioredis]`** | Menyediakan simulasi server Redis *in-memory* asinkron untuk pengujian tiket WebRTC, *rate limiting*, dan *session state*.

 |
| **`pytest-cov`** | Mengukur persentase cakupan baris dan percabangan kode (*code coverage*) pada modul produksi. |

---

#### 🏗 2. Directory Tree

```text
tests/
├── factories/                  # Entitas generator & async model data seeder (Polyfactory / Faker)
│   ├── user_factory.py         # Seeder entitas User & kredensial Argon2id
│   ├── session_factory.py      # Seeder entitas Sesi Percakapan, Ringkasan, & Transkrip
│   └── audit_factory.py        # Seeder entitas Persetujuan (Consent) & Crisis Audit Log
├── fixtures/                   # Konfigurasi pengujian global & external mock providers
│   ├── mocks/                  # Mock layanan eksternal AI, Redis, & PDF Worker
│   │   ├── mock_redis.py       # In-memory fakeredis async (WebRTC ticket, rate limit, cache)
│   │   ├── mock_stt.py         # Mock adapter STT Whisper Groq (segmented audio-to-text)
│   │   ├── mock_llm.py         # Mock adapter LLM Gemini Flash-Lite / Groq (AsyncGenerator token)
│   │   ├── mock_tts.py         # Mock adapter TTS Google Chirp 3 HD (AsyncGenerator audio PCM/Opus)
│   │   └── mock_weasyprint.py  # Mock rendering HTML ke PDF & antrean worker ARQ/Dramatiq
│   ├── app.py                  # Inisialisasi httpx.AsyncClient (ASGITransport) & dependency_overrides
│   └── database.py             # AsyncSession transaction isolation & Savepoint rollback interceptor
├── unit/                       # 0% Network/DB. Validasi Pydantic v2, processor Pipecat, & filter aturan
├── integration/                # Logika domain Service, PostgreSQL RLS, Enkripsi AES-GCM, & Redis state
├── e2e_endpoints/              # Simulasi HTTP client utuh (Routing, Cookie Auth, Rate Limit, Status Code)
├── conftest.py                 # Pytest root configuration, network blocker, & loader fixture otomatis
└── pytest.ini                  # Flag konfigurasi global runner Pytest & asyncio_mode

```

---

#### 📂 3. Layer Definitions, Scope & Responsibilities

Setiap lapisan pengujian memiliki batasan dependensi (*dependency boundaries*) yang ketat untuk menjaga kecepatan eksekusi dan akurasi isolasi masalah:

##### 3.1 `/tests/factories`

Lapisan penghasil objek data tiruan (*data generation*) berbasis model entitas SQLAlchemy 2.0 dan skema Pydantic v2.

* **Fungsi & Lingkup:**
* Membangun *instance* model data (`User`, `ConversationSession`, `MessageTranscript`, `UserConsent`, `CrisisLog`) dengan nilai bawaan yang valid (*valid default state*).


* Menangani pembuatan relasi data bertingkat (*Parent-Child entities*) secara otomatis.




* **Larangan:**
* Dilarang meletakkan logika asersi (`assert`) di dalam file factory.


* Dilarang menjalankan operasi `.commit()` permanen di luar sesi *savepoint* pengujian.





##### 3.2 `/tests/fixtures`

Lapisan penyedia status lingkungan (*environment states*) dan komponen tiruan (*mocks*).

* **Fungsi & Lingkup:**
* Menyediakan `httpx.AsyncClient` dan manajemen `app.dependency_overrides` yang bersih di setiap siklus pengujian.


* Menyediakan intersepsi transaksi database asinkron (`AsyncSession` + `begin_nested()`) agar setiap pengujian kembali ke status bersih (*rollback*).


* Memusatkan seluruh *mocking* untuk layanan pihak ketiga: STT (Groq Whisper / Azure), LLM (Gemini Flash-Lite / Groq), TTS (Google Chirp 3 HD), Redis (`fakeredis`), dan WeasyPrint.




* **Larangan:**
* Dilarang menjalankan skenario pengujian bisnis atau asersi fitur di dalam file fixture.





##### 3.3 `/tests/unit`

Lapisan pengujian independen berkecepatan tinggi tanpa dependensi jaringan maupun basis data (**0% I/O**).

* **Fungsi & Lingkup:**
* Menguji skema validasi input/output **Pydantic v2** (memastikan *parsing* melempar `ValidationError` jika struktur payload cacat).


* Menguji fungsi utilitas murni (*stateless helpers*), seperti fungsi kriptografi *envelope encryption* AES-256-GCM (NF-06) dan pembuatan hash Argon2id (F-01) secara terisolasi.


* Menguji *Custom Processor* pada pipeline suara secara murni: **Sentence Buffer Processor** (NF-01), **Normalisasi/Koreksi Otomatis Teks STT** (NF-03), dan **Aturan Cepat Deteksi Krisis (< 50 ms)** (F-08).




* **Larangan:**
* Dilarang membuka koneksi ke PostgreSQL maupun Redis (termasuk *in-memory database*) di layer ini.


* Dilarang memicu pemanggilan HTTP/WebRTC nyata ke endpoint eksternal.





##### 3.4 `/tests/integration`

Lapisan pengujian interaksi antar-modul internal sistem dengan penyimpanan data dan layanan eksternal yang di-*mock*.

* **Fungsi & Lingkup:**
* Menguji eksekusi logika domain pada *Service Layer* yang berinteraksi langsung dengan PostgreSQL (`AsyncSession`) dan `fakeredis`.


* Memverifikasi berjalannya kebijakan **Row-Level Security (RLS)** di PostgreSQL sehingga pengguna A tidak pernah bisa membaca riwayat sesi pengguna B (F-06).


* Menguji gerbang persetujuan pengguna (**Consent Gate** — UC8) sebelum transkrip didekripsi (F-05) atau diekspor ke PDF (F-07), serta memastikan pencatatan *audit trail append-only* berjalan konsisten.


* Menguji alur orkestrasi *Worker* (ARQ/Dramatiq) dalam membuat ringkasan pasca-sesi (F-04) menggunakan adapter LLM yang telah di-*mock*.




* **Larangan:**
* Dilarang menyentuh server API pihak ketiga (Groq, Google Cloud, Azure) secara riil; seluruh interaksi eksternal wajib melewati antarmuka *mock adapter* (NF-09).





##### 3.5 `/tests/e2e_endpoints`

Lapisan pengujian fungsional menyeluruh dari sudut pandang klien HTTP (*black-box testing*).

* **Fungsi & Lingkup:**
* Mengirimkan simulasi HTTP Request (`GET`, `POST`, `PUT`, `DELETE`) melalui `httpx.AsyncClient`.


* Memverifikasi rantai eksekusi lengkap: `Route -> Middleware (CORS/CSRF/Rate Limit) -> Dependency Injection -> Pydantic Validator -> Service -> Database`.


* Memvalidasi siklus autentikasi (F-01): penerbitan *access token* pendek, perputaran *refresh token* pada cookie `httpOnly + Secure + SameSite`, deteksi pemakaian ulang token, serta validasi header `Origin`.


* Memvalidasi HTTP *status code*, format *header* (seperti `Content-Disposition` saat mengunduh PDF langsung tanpa URL publik pada F-07), dan struktur JSON *response*.




* **Larangan:**
* Dilarang memanipulasi logika internal *service* di tengah *test case*; biarkan siklus request HTTP berjalan secara utuh dari luar ke dalam.





---

#### 🛠 4. Aturan Krusial Pengujian (Universal & Serenity-AI Testing Rules)

##### Aturan A: Larangan Mengubah `await session.commit()` pada Kode Produksi

* **Aturan:** Dilarang mengganti metode `await session.commit()` menjadi `await session.flush()` di dalam kode aplikasi utama hanya agar pengujian dapat melakukan *rollback*.


* **Mekanisme Standar:** Gunakan teknik pembungkusan transaksi asinkron (*Async Nested Transaction / Savepoint*) melalui `await connection.begin_nested()` pada `fixtures/database.py`. Setiap pemanggilan `.commit()` di kode produksi hanya akan mengesahkan *savepoint* internal, dan seluruh transaksi akan dibatalkan (`await transaction.rollback()`) secara otomatis begitu satu fungsi pengujian selesai.



##### Aturan B: Siklus Hidup Data Tiruan (Dynamic vs. Deterministic Data)

* **Negative Test & Safety Evaluation (Skenario Kegagalan & Krisis):** Wajib menggunakan nilai deterministik yang dikunci (*hardcoded values*). Nilai batas kesalahan harus eksplisit (misal: token kedaluwarsa, password kurang dari panjang minimum, serta set kalimat uji krisis eksplisit/tersirat dan pengecoh netral seperti *"mati lampu"* untuk F-08).


* **Positive Test (Skenario Berhasil):** Wajib menggunakan generator data acak (`Faker` / `Polyfactory`) yang dideklarasikan di dalam cakupan fungsi pengujian (*local function scope*).


* **Larangan Variabel Global:** Dilarang mendeklarasikan objek data tiruan di tingkat *root* modul pengujian guna menghindari benturan *Unique/Duplicate Constraint* antar-pengujian.



##### Aturan C: Integritas Relasi Data (Relational Integrity)

* **Aturan Hierarki:** Saat menguji entitas anak (*Child Entity*) yang memiliki dependensi kunci asing (*Foreign Key*) atau kebijakan RLS—seperti `MessageTranscript`, `UserConsent`, atau `CrisisAuditLog`—entitas induk (`User` dan `ConversationSession`) wajib dibuat terlebih dahulu menggunakan *Factory*.


* **Sinkronisasi Mock State:** Nilai balikan dari komponen *Mock* (seperti ID sesi di `fakeredis` atau tiket WebRTC) wajib disinkronkan dengan ID aktual yang dibuat oleh *Factory* sebelum dieksekusi oleh *service*.



##### Aturan D: Isolasi Pengujian Dependency & State Context (FastAPI Native)

* Pengujian endpoint fitur bisnis (seperti melihat riwayat F-06 atau ekspor PDF F-07) tidak boleh bergantung pada pemanggilan endpoint `/auth/login` secara berulang-ulang.


* Gunakan mekanisme resmi **`app.dependency_overrides`** milik FastAPI untuk menyuntikkan objek pengguna aktif (`get_current_user`) secara langsung ke dalam konteks pengujian, lalu wajib panggil `app.dependency_overrides.clear()` saat *teardown*.



##### Aturan E: Zero External Network Policy

* Seluruh *suite* pengujian wajib dapat berjalan hingga lulus 100% dalam kondisi komputer terputus dari jaringan internet (*offline*).


* Pasang interseptor `respx` secara global di `conftest.py` untuk memblokir seluruh trafik HTTP/HTTPS keluar yang tidak terdaftar di dalam *mock*, sehingga mencegah terpakainya kuota *free tier* Groq, Google AI Studio, maupun Google Cloud TTS secara tidak sengaja.



##### Aturan F: Privasi, Kepatuhan UU PDP & Log Scrubbing Assertion 🔒

* **Larangan Kebocoran PII/Cerita di Log:** Sesuai prinsip keamanan Serenity-AI dan UU PDP No. 27/2022, isi percakapan pengguna, transkrip, maupun teks hasil STT **dilarang keras** muncul pada *log*, *trace* OpenTelemetry, atau *stdout* selama pengujian berlangsung.


* **Asersi Scrubbing Wajib:** Pengujian integrasi pada modul *logging/observability* wajib menyertakan asersi yang memverifikasi bahwa saat terjadi error atau deteksi krisis, sistem log hanya mencatat metadata aman (`session_id`, durasi, status, kode error) dan menyensor teks percakapan mentah.



---

#### ⚡ 5. Aturan Wajib Pengujian Asinkron (Mandatory Async Testing Rules)

Mengingat seluruh I/O pada backend Serenity-AI berjalan secara asinkron (*non-blocking*), pelanggaran terhadap aturan berikut akan menyebabkan *flaky test* atau galat `RuntimeError: Event loop is closed`:

1. **Kewajiban `httpx.AsyncClient` (`ASGITransport`):**
* Dilarang menggunakan `fastapi.testclient.TestClient` sinkron pada pengujian yang menyentuh database `AsyncSession` atau Redis asinkron.


* Seluruh pengujian di `/tests/e2e_endpoints/` wajib dideklarasikan dengan `async def` dan memanggil endpoint melalui `async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:`.




2. **Standar Mocking Coroutine vs. Async Stream:**
* Untuk metode adapter asinkron biasa (misalnya `stt_adapter.transcribe_segment(audio_bytes)` pada Whisper Groq), gunakan `unittest.mock.AsyncMock`.


* Untuk metode *streaming* bertahap (misalnya `llm_adapter.stream_chat()` dan `tts_adapter.streaming_synthesize()` pada Chirp 3 HD), mock **wajib** berupa fungsi generator asinkron (`async def mock_stream(): yield chunk`), bukan mengembalikan `list` statis.




3. **Pencegahan Un-awaited Coroutine & Hanging Stream:**
* Setiap pengujian yang membuka aliran data (*stream*) atau memicu *background task* wajib mengonsumsi atau menutup (*cancel/drain*) aliran tersebut sebelum fungsi pengujian selesai.
* Konfigurasi `pytest.ini` wajib memperlakukan peringatan `RuntimeWarning: coroutine '...' was never awaited` sebagai kegagalan pengujian (*error*).



---

#### 🎙 6. Protokol Konfigurasi Fixture Kritis (Critical Fixture Blueprints)

##### 6.1 Simulasi WebRTC Ticket Auth (One-Time Ticket via `fakeredis`)

Karena WebSocket dan sinyal SmallWebRTC di peramban tidak dapat mengirim header `Authorization` kustom, autentikasi sinyal menggunakan tiket sekali pakai berumur pendek yang disimpan di Redis.

* **Konfigurasi Fixture (`tests/fixtures/mocks/mock_redis.py`):**
* Menggunakan `fakeredis.aioredis.FakeRedis(decode_responses=True)` yang diinjeksi ke *dependency* Redis aplikasi.
* Setiap akhir fungsi pengujian wajib memanggil `await fake_redis.flushall()` agar tidak ada sisa tiket atau *counter rate-limit* yang bocor ke pengujian berikutnya.




* **Matriks Skenario Uji Wajib (`tests/integration/test_webrtc_ticket.py`):**
1. **Valid Single-Use Handshake (Positive):** Tiket diterbitkan oleh endpoint terautentikasi $\rightarrow$ tersimpan di Redis dengan TTL $\rightarrow$ divalidasi saat *handshake* sinyal WebRTC $\rightarrow$ berhasil terhubung dan tiket seketika terhapus dari Redis (atomik).


2. **Replay Attack Prevention (Negative):** Tiket yang sama digunakan untuk percobaan koneksi kedua $\rightarrow$ ditolak dengan status `401 Unauthorized`.


3. **Expired Ticket Rejection (Negative):** Simulasi TTL tiket habis di Redis $\rightarrow$ koneksi sinyal ditolak dengan status `401 Unauthorized`.


4. **Forged Ticket Rejection (Negative):** Pengiriman string UUID acak yang tidak pernah diterbitkan server $\rightarrow$ ditolak seketika.





##### 6.2 Mocking Stream Pipecat Voice Pipeline & Safety Guard

Untuk mencegah *deadlock* dan ketergantungan pada perangkat keras audio/jaringan, diberlakukan pemisahan lingkup pengujian yang tegas pada pipeline suara:

* **Batasan Absolut:** Pengujian otomatis Pytest **tidak menguji** negosiasi transport WebRTC fisik (SDP exchange, ICE candidate) maupun model biner Silero VAD secara langsung. Hal tersebut diuji pada *smoke test* / demonstrasi langsung.


* **Fokus Pengujian Otomatis pada Custom Processors & Adapters:**
1. **Sentence Buffer Processor (NF-01):**
* Uji unit menyuplai potongan token bertahap dari `mock_llm.py` (misal: `["Aku ", "paham ", "perasaanmu. ", "Tetap ", "tenang ", "ya."]`).


* Asersi memvalidasi bahwa *buffer* menahan potongan kata dan hanya meneruskan kalimat utuh ke adapter TTS saat menemui batas tanda baca kalimat (`"Aku paham perasaanmu."`, lalu `"Tetap tenang ya."`).




2. **Deteksi Krisis Berlapis & Interupsi Stream (F-08):**
* **Lapis 1 (Aturan Cepat Sinkron):** Menguji filter kata kunci pada teks hasil STT harus mengembalikan status krisis dalam waktu eksekusi `< 50 ms` dan memblokir pemanggilan LLM normal.


* **Lapis 2 & 3 (Klasifikasi Paralel & Pemeriksaan Kalimat Output):** Menguji bahwa apabila klasifikator paralel atau *buffer* kalimat mendeteksi indikasi berbahaya, aliran ke TTS segera dibatalkan (*cancelled/drained*), sistem memicu sinyal *pop-up* rujukan hotline **beserta** mengirimkan respons empatik berbasis *safe-messaging* (sistem tidak boleh diam membisu), dan mencatat log krisis terenkripsi (NF-06).




3. **Circuit Breaker & Graceful Degradation (NF-04 & NF-09):**
* Menguji skenario ketika `mock_stt.py`, `mock_llm.py`, atau `mock_tts.py` sengaja diatur melempar error `429 Too Many Requests` atau `TimeoutError`.


* Asersi memvalidasi bahwa *circuit breaker* langsung mengalihkan panggilan ke provider cadangan (misal: Gemini Flash-Lite $\rightarrow$ Model Groq) atau menurunkan sesi ke **Mode Teks** (NF-04) dengan pesan pemberitahuan yang jelas tanpa melakukan *infinite retry loop*.







---

#### ⚙️ 7. Standar Konfigurasi `pytest.ini`

```ini
[pytest]
minversion = 8.0
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
asyncio_mode = auto
asyncio_default_fixture_loop_scope = function
addopts = -ra -q --strict-markers
filterwarnings =
    error::RuntimeWarning
    ignore::DeprecationWarning

```

---

#### 🚀 8. Perintah Eksekusi Terminal

```bash
# 1. Jalankan seluruh suite pengujian secara menyeluruh
pytest -s -v

# 2. Jalankan Unit Test (Sangat Cepat, 0% DB/Network - Skema Pydantic, Buffer Kalimat, Filter Krisis)
pytest tests/unit/ -v

# 3. Jalankan Integration Test (Service Logic, PostgreSQL RLS, Enkripsi AES-GCM, FakeRedis, Consent Gate)
pytest tests/integration/ -v

# 4. Jalankan E2E Endpoints Test (Simulasi penuh httpx.AsyncClient, Cookie Auth, Rate Limit, Ekspor PDF)
pytest tests/e2e_endpoints/ -v

# 5. Jalankan pengujian spesifik berdasarkan kata kunci fitur (misal: crisis, ticket, consent)
pytest -k "crisis" -v

# 6. Jalankan pengujian beserta laporan cakupan kode (Code Coverage)
pytest --cov=app --cov-report=term-missing

# 7. Pemeriksaan kualitas kode statis & tipe data (Sesuai standar CI Bagian 4.4)
ruff check .
mypy app tests

```