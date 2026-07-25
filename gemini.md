# 📌 AI Context & Technical Reference: Discord Voice & Music Bot (v2.1.0 Pro & Public Edition)

> **Dokumen ini adalah konteks utama untuk AI Coding Agent (Gemini / Antigravity)**.
> Berisi dokumentasi arsitektur, pola concurrency, alur audio resolver, database schema, serta daftar perintah lengkap untuk pengembangan dan pemeliharaan projek ini.

---

## 📁 Struktur File Projek (`o:\Codingan\Bot Discord\`)

```
Bot Discord/
├── main.py                      # Entrypoint utama bot, load .env, load Cogs, sync slash commands
├── bot.py                       # Launcher forwarder (kompatibel dengan Pterodactyl 'python bot.py' -> main.main())
├── config.py                     # Loader variabel .env, startup validation, theme colors, FFmpeg opts, banner
├── requirements.txt              # Pinned Python dependencies (discord.py, PyNaCl, davey, yt-dlp, aiosqlite)
├── .env.example                  # Template variabel lingkungan / secrets
├── .gitignore                    # Exclude rule untuk .env, *.db, logs, __pycache__
├── database/
│   ├── db.py                     # Inisialisasi & migrasi SQLite async (aiosqlite)
│   └── models.py                 # Async ORM & helper queries (guild_settings, play_history)
├── core/
│   ├── music_queue.py            # State MusicQueue, sync get_queue(), & asyncio.Lock per guild
│   ├── audio_resolver.py         # Tier 1 Local yt-dlp Engine & Tier 2/3 Backup APIs (Azbry, Theresav)
│   ├── spotify_parser.py         # Multi-Strategy Spotify HTML & oEmbed metadata parser
│   ├── lyrics.py                 # LRCLIB & Direct Google Lyrics HTML Scraper (Tier 1 Local)
│   ├── autoplay_engine.py        # Local Recommendation Graph & 4-Tier AutoPlay Engine
│   └── cache.py                  # TTLCache in-memory wrapper (cachetools)
├── cogs/
│   ├── music_commands.py         # Perintah musik, /play autocomplete, !p, !skip, !stop, !join, !leave, dll.
│   ├── music_controls_view.py    # UI Components (MusicControlView, QueuePaginatorView, SearchSelectView)
│   ├── settings_commands.py      # Setting per-guild (!247, !setchannel, !loop, !autoplay, !vol)
│   ├── utility_commands.py       # Perintah utility & 3-Page Paginated HelpView (!ping, !stats, !invite, !help)
│   ├── events.py                 # Global event handlers (on_ready, on_guild_remove, on_command_error)
│   └── voice_manager.py          # Centralized thread-safe 24/7 voice reconnect manager
├── ui/
│   └── embeds.py                 # Builder Kenium-Style Discord Embeds (build_success, build_error, build_info)
├── data/
│   └── similar_artists.json      # Pemetaan Grafik Artis Sejenis (AutoPlay)
├── logs/
│   └── bot.log                   # Log rotasi otomatis (RotatingFileHandler 5MB x 3)
├── README.md                     # Panduan setup GitHub & Pterodactyl deployment
└── CHANGELOG.md                  # Catatan riwayat perubahan projek
```

---

## 🏗️ 1. Core Architecture & Design Patterns

### A. State Management & Concurrency
- **Synchronous Queue Lookup (`get_queue`)**: [`core/music_queue.py`](file:///o:/Codingan/Bot%20Discord/core/music_queue.py) menyediakan `get_queue(guild_id)` sebagai fungsi sinkron untuk mencegah bentrokan event loop saat dipanggil dari UI View constructors.
- **Guild Lock (`mq.lock`)**: Setiap mutasi pada antrean (`mq.queue`, `mq.current`, `mq.is_playing`) dilindungi `asyncio.Lock` per guild.
- **Voice Connection Lock (`mq.voice_lock`)**: [`cogs/voice_manager.py`](file:///o:/Codingan/Bot%20Discord/cogs/voice_manager.py) menggunakan `ensure_voice_connected(guild, mq)` yang dikunci oleh `mq.voice_lock` untuk menjamin koneksi 24/7 tanpa race condition.

### B. UI System & Embed Styling
- **100% Kenium-Style Embeds**: Seluruh output bot (pesan sukses, info, error, volume, antrean, join/leave) dikemas dalam **Discord Embeds** via helper [`ui/embeds.py`](file:///o:/Codingan/Bot%20Discord/ui/embeds.py) (`build_success_embed`, `build_error_embed`, `build_info_embed`).
- **3-Page Interactive Help Paginator**: Perintah `!help` menampilkan Embed 3 Halaman dengan tombol navigasi `◀️` & `▶️` di [`cogs/utility_commands.py`](file:///o:/Codingan/Bot%20Discord/cogs/utility_commands.py).
- **Slash Command Autocomplete**: Perintah `/play query:` mendukung pencarian real-time autocomplete langsung di UI chat Discord.

---

## ⚡ 2. Audio Resolution & Spotify Engine

### A. Tier 1 Local `yt-dlp` Audio Resolution Engine (`core/audio_resolver.py`)
1. **Tier 1 (Local Process Primary):** Mengekstrak stream audio secara langsung menggunakan `yt-dlp` lokal di HomeLab/VPS via `asyncio.to_thread(_yt_dlp_extract_sync, query)`.
2. **FFmpeg Header Pass-Through:** `audio_resolver` mengekspor `http_headers` yang diteruskan ke FFmpeg `before_options` (`-headers`) untuk mencegah `HTTP error 403 Forbidden` pada CDN YouTube (`googlevideo.com`).
3. **Tier 2/3 Backup Web APIs:** Azbry, Theresav, Vreden, dan AlwaysCodex API bertindak sebagai pencadang jika terjadi kegagalan scraping.

### B. Multi-Strategy Spotify Parser (`core/spotify_parser.py`)
- Mendukung single track, playlist, dan album Spotify tanpa membutuhkan Client ID / Client Secret API resmi.
- Ekstraksi menggunakan oEmbed API, script tag JSON (`__NEXT_DATA__`, `initial-state` Base64 decoding), dan HTML regex fallback.
- Menyimpan metadata `playlist_name`, `playlist_index`, dan `playlist_total` yang ditampilkan di embed *Now Playing* & *Queue*.

---

## 💾 3. Database Schema SQLite (`database/db.py`)

- **Tabel `guild_settings`**:
  `guild_id` (PK), `bound_channel_id`, `is_247` (0/1), `loop_mode` ('off'/'track'/'queue'), `volume` (float), `autoplay` (0/1).
- **Tabel `play_history`**:
  `id` (PK AUTO), `guild_id`, `title`, `url`, `author`, `played_at`.

---

## 🎵 4. Daftar Perintah Bot (Prefix Utama: `!` | Alternatif: `m!`, `M!` atau `/` Slash Command)

| Perintah | Slash Command | Deskripsi |
| :--- | :--- | :--- |
| `!p <judul/link>` | `/play` | Memutar lagu/playlist (YouTube & Spotify) + Autocomplete |
| `!join` / `!j` | `/join` | Menghubungkan bot ke Voice Channel |
| `!leave` / `!dc` | `/leave` | Mengeluarkan bot dari Voice Channel |
| `!skip` / `!s` | `/skip` | Melompati lagu (Instant / Vote Skip) |
| `!stop` | `/stop` | Menghentikan pemutaran & mengosongkan antrean |
| `!pause` / `!resume` | `/pause`, `/resume` | Jeda atau melanjutkan pemutaran musik |
| `!nowplaying` (`!np`)| `/nowplaying` | Detail lagu diputar + progress bar + panel tombol |
| `!queue` / `!q` | `/queue` | Menampilkan antrean lagu dengan paginasi |
| `!seek <mm:ss>` | - | Melompat ke timestamp/detik tertentu |
| `!skipto <nomor>` | - | Melompat langsung ke nomor lagu tertentu |
| `!previous` / `!prev` | - | Memutar ulang lagu sebelumnya dari riwayat DB |
| `!history` | - | Menampilkan 10 lagu terakhir yang diputar |
| `!setchannel` | `/setchannel` | Mengatur Voice Channel 24/7 khusus server (Admin) |
| `!247` | `/247` | Toggle mode stay 24/7 per server (Admin) |
| `!loop` | `/loop` | Mode loop (`off`, `track`, `queue`) |
| `!autoplay` | `/autoplay` | Toggle rekomendasi lagu otomatis |
| `!vol <1-150>` | `/volume` | Mengatur volume pemutaran (1-150%) |
| `!lyrics` | - | Mencari & menampilkan lirik lagu (Local & LRCLIB) |
| `!search <query>` | - | Mencari 5 pilihan lagu via Dropdown Menu |
| `!radio [stasiun]`| - | Memutar radio Live 24/7 (`lofi`, `indonesia`, `chill`) |
| `!help` | `/help` | Menu bantuan 3 halaman interaktif dengan tombol `◀️` `▶️` |
| `!invite` / `!ping` | `/ping` | Link invite bot publik & ping latency |

---

## 🐧 5. Setup & Deployment Quick Guide

```bash
# 1. Salin environment file
cp .env.example .env

# 2. Install dependensi
pip install -r requirements.txt

# 3. Menjalankan bot
python main.py
# atau
python bot.py
```
