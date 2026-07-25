# CHANGELOG — Discord Music Bot (v2.1.0 Pro Edition)

## [2.1.0 Pro Edition] - 2026-07-26

### ⚡ Tier 1 Local Processing & Direct Stream Resolution
- **Local `yt-dlp` Primary Engine**: Resolusi audio stream YouTube & pencarian kata kunci (`ytsearch5:`) menggunakan pemrosesan `yt-dlp` lokal di HomeLab/VPS tanpa ketergantungan API pihak ketiga.
- **FFmpeg User-Agent Header Pass-Through**: Menambahkan opsi `-headers` ke FFmpeg `before_options` untuk mencegah `HTTP error 403 Forbidden` pada stream URL YouTube CDN (`googlevideo.com`).
- **Local Lyrics & AutoPlay**: LRCLIB + Direct Google HTML Lyrics Scraper sebagai Tier 1 pemroses lirik lokal; AutoPlay engine 100% menggunakan grafik lokal.

### 🎨 100% Kenium-Style Discord Embeds
- **Universal Embed Formatting**: Seluruh pesan respon bot (sukses, info, loading, error, volume, antrean, join/leave) diformat sebagai **Discord Embeds** via helper [`ui/embeds.py`](file:///o:/Codingan/Bot%20Discord/ui/embeds.py) (`build_success_embed`, `build_error_embed`, `build_info_embed`).
- **Clean UI Consistency**: Warna status yang presisi (`COLOR_SUCCESS`, `COLOR_ERROR`, `COLOR_PRIMARY`) di seluruh interaksi pesan.

### ⚡ Slash Command Autocomplete (`/play query`)
- **Real-Time Search Suggestions**: Autocomplete callback (`@play.autocomplete('query')`) pada [`cogs/music_commands.py`](file:///o:/Codingan/Bot%20Discord/cogs/music_commands.py#L260) yang menampilkan 5 rekomendasi lagu secara *real-time* langsung di UI chat Discord saat pengguna mengetik `/play query: <judul>`.

### 📖 3-Page Paginated Help Menu & Prefix Default `!`
- **Primary Prefix `!`**: Prefix default bot diubah dari `m!` menjadi `!` (dengan tetap mendukung `m!`, `M!`, dan `/` Slash Command).
- **3-Page Help Paginator**: Perintah `!help` dipecah menjadi 3 halaman (🎵 Pemutaran Musik, 🎛️ Kontrol Audio, 📌 Server & Utility) lengkap dengan tombol navigasi interaktif `◀️` dan `▶️`.

### 📚 Spotify Multi-Strategy Parser & Playlist Position
- **Robust Spotify Scraper**: Multi-strategy parser (oEmbed API, script tag JSON extraction `__NEXT_DATA__`, `initial-state` Base64, & regex fallback) tanpa membutuhkan Spotify API key resmi.
- **Playlist Tracker**: Menampilkan nama playlist (`📚 Playlist Spotify`) dan urutan lagu (`📊 Urutan Playlist: Lagu #X dari Y`) pada embed *Now Playing* dan `!queue`.

### 🛠️ Pterodactyl Container Fix & Code Cleanup
- **Pterodactyl Entrypoint Fix**: [`bot.py`](file:///o:/Codingan/Bot%20Discord/bot.py) mengeksekusi `asyncio.run(main.main())` untuk mencegah *container exit code 0*.
- **Filter Cleanup**: Menghapus opsi audio filter FFmpeg (`bassboost`, `nightcore`, `8d`) untuk menjaga kejernihan kualitas suara.

---

## [2.0.0 Pro Edition] - 2026-07-25

### 🔒 Keamanan & Secret Isolation (P0)
- **Environment Secrets**: Token bot (`DISCORD_TOKEN`) dan API Key dipindahkan dari source code ke file `.env`.
- **Startup Protection**: [`config.py`](file:///o:/Codingan/Bot%20Discord/config.py) memvalidasi token dan menghentikan startup dengan error log jika token belum diisi.
- **Git Excludes**: [` .gitignore`](file:///o:/Codingan/Bot%20Discord/.gitignore) ditambahkan untuk meng-exclude `.env`, database SQLite, log file, dan cache temporary files.

### 🏗️ Arsitektur Modular Cogs & Concurrency (P0 & P1)
- **Modular Project Structure**: Refactor dari 1 file monolitik `bot.py` menjadi Cogs modular: `main.py`, `config.py`, `database/`, `core/`, `cogs/`, `ui/`, `data/`, `logs/`.
- **Reused Global ClientSession**: `bot.session` (`aiohttp.ClientSession`) dibuka global saat startup dan digunakan seluruh HTTP fetcher.
- **Synchronous Queue State (`get_queue`)**: Mengubah `get_queue()` dan `remove_guild_queue()` menjadi fungsi sinkron pada [`core/music_queue.py`](file:///o:/Codingan/Bot%20Discord/core/music_queue.py#L52), menghilangkan bug `This event loop is already running`.
- **Mutex Lock per Guild**: Mutasi antrean dilindungi `asyncio.Lock` per guild (`mq.lock`).
- **Fix Memory Leak UI**: Views Now Playing lama secara otomatis di-`stop()` dan tombol-tombolnya di-disable sebelum pesan baru dikirim.
- **TTLCache Modern**: Resolusi audio disimpan ke `cachetools.TTLCache(maxsize=500, ttl=3600)` pada [`core/cache.py`](file:///o:/Codingan/Bot%20Discord/core/cache.py).

### ⚡ Audio Resolution & Voice Reconnect (P1)
- **Parallel Audio Race Engine**: [`core/audio_resolver.py`](file:///o:/Codingan/Bot%20Discord/core/audio_resolver.py) mengeksekusi request audio resolver secara paralel (`asyncio.as_completed`).
- **Centralized Voice Connection Manager**: `ensure_voice_connected(guild, mq)` dilindungi `mq.voice_lock` per guild pada [`cogs/voice_manager.py`](file:///o:/Codingan/Bot%20Discord/cogs/voice_manager.py#L10-L45).

### 💾 Persistence & Per-Guild Config (P1)
- **SQLite Database (`bot_database.db`)**: `database/db.py` & `models.py` (`aiosqlite`) menyimpan setting per guild (`is_247`, `loop_mode`, `volume`, `autoplay`, `bound_channel_id`) dan `play_history`.
- **Per-Guild 24/7 Channel**: Command `!setchannel [#channel]` (khusus Admin / `manage_guild`) untuk mendaftarkan Voice Channel 24/7 per server.

### ✨ Fitur Baru & Slash Commands (P2)
- **Slash Commands (`/`)**: Mendukung Slash Command (`commands.hybrid_command`) untuk perintah utama.
- **Commands Baru**:
  - `!join` / `!leave`: Menghubungkan & mengeluarkan bot dari Voice Channel.
  - `!previous` / `!prev`: Memutar ulang lagu sebelumnya dari database.
  - `!history`: Menampilkan 10 lagu terakhir yang diputar di server.
- **UI Progress Bar Fix**: Badge `[🔴 LIVE STREAM] Radio 24/7` pada [`ui/embeds.py`](file:///o:/Codingan/Bot%20Discord/ui/embeds.py#L5) hanya khusus muncul untuk radio live.
- **Cooldown & Limits**: Cooldown 3 detik per user & limit antrean maksimal 500 lagu.
- **Rotating Log File**: Logging otomatis ke `logs/bot.log` (`RotatingFileHandler` 5MB x 3 backup).
