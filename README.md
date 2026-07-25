# 🎵 Bot Discord Music (v2.1.0 Pro & Public Edition)

<div align="center">

[![Python Version](https://img.shields.io/badge/Python-3.10%2B-blue.svg?style=for-the-badge&logo=python)](https://www.python.org/)
[![Discord.py](https://img.shields.io/badge/Discord.py-v2.4%2B-5865F2.svg?style=for-the-badge&logo=discord)](https://github.com/Rapptz/discord.py)
[![License](https://img.shields.io/badge/License-MIT-green.svg?style=for-the-badge)](LICENSE)

**Bot Discord Voice & Music 24/7 publik yang sangat cepat, hemat resource, dan kaya fitur.**  
*Dirancang khusus untuk performa tinggi, pemrosesan lokal, dan visual interaktif yang memanjakan pengguna.*

</div>

---

## ✨ Fitur Unggulan

- ⚡ **Tier 1 Local `yt-dlp` Resolution Engine**: Resolusi audio super cepat langsung di server lokal/HomeLab/VPS tanpa ketergantungan API pihak ketiga yang lambat.
- 🎨 **100% Kenium-Style Discord Embeds**: Semua pesan output, notifikasi, error, dan kontrol bot diformat dalam Discord Embeds yang bersih, modern, dan sangat premium.
- ⚡ **Slash Command Autocomplete (`/play query`)**: Menampilkan rekomendasi pilihan 5 lagu secara *real-time* langsung di kolom chat Discord saat mengetik `/play`.
- 📚 **Spotify Playlist Tracker & Multi-Strategy Parser**: Mendukung Single Track, Playlist, dan Album Spotify tanpa membutuhkan API key resmi, lengkap dengan penanda urutan playlist (`Lagu #X dari Y`).
- 📖 **3-Page Paginated Help Menu**: Menu bantuan `!help` interaktif 3 halaman dengan tombol navigasi geser `◀️` dan `▶️`.
- 📻 **Smart AutoPlay Engine**: Rekomendasi lagu pintar berbasis *Graph Artis Sejenis* (`similar_artists.json`) & *Mood Vibe Alignment*.
- 📌 **Voice Channel 24/7 Per Server**: Konfigurasi Voice Channel 24/7 khusus per server (`!setchannel [#channel]`).
- 💾 **Database SQLite Persistence**: Mode 24/7, volume, perulangan, dan autoplay tersimpan permanen di database.
- 📜 **Multi-API Lyrics Engine**: Mencari lirik lagu via LRCLIB & Direct Google Scraper dengan pembersih judul pintar (*Smart Title Cleaner*).
- 🗳️ **Sistem Fair-Play Voting**: Vote Skip & Vote Stop dinamis untuk menjaga keharmonisan pendengar di Voice Channel.
- 🛡️ **E2EE Voice Support**: Kompatibel dengan protokol enkripsi suara Discord DAVE terbaru (`davey` & `PyNaCl`).

---

## 📁 Struktur Proyek

```
Bot Discord/
├── main.py                      # Entrypoint utama bot & Cogs loader
├── bot.py                       # Launcher forwarder (kompatibel dengan Pterodactyl 'python bot.py')
├── config.py                     # Environment loader, startup guard, & konstanta
├── requirements.txt              # Pinned Python dependencies
├── .env.example                  # Template variabel lingkungan
├── .gitignore                    # Exclude rules
├── database/                     # SQLite database module
├── core/                         # Queue, Audio Resolver (yt-dlp Tier 1), Spotify, Lyrics, & AutoPlay engine
├── cogs/                         # Discord Cogs (Music, Settings, Utility, Events, Voice Manager)
├── ui/                           # Kenium-Style Discord Embed builders
├── data/                         # JSON data (similar_artists.json)
└── logs/                         # File log rotasi otomatis
```

---

## ⚙️ Persyaratan Sistem & Instalasi

### 1. Requirements System (Linux / VPS / Pterodactyl)
- Python `3.10` atau lebih baru
- `FFmpeg` terinstall pada OS host
- `libffi-dev` & `libnacl-dev`

```bash
# Ubuntu / Debian
sudo apt update && sudo apt install -y python3 python3-pip ffmpeg libffi-dev libnacl-dev
```

### 2. Clone Repository & Setup Environment
```bash
git clone https://github.com/Ardixzz/Bot-Discord-by-ardixzz.git
cd Bot-Discord-by-ardixzz

# Salin template environment file
cp .env.example .env
```

Buka file `.env` dan masukkan **Discord Bot Token** milikmu:
```env
DISCORD_TOKEN=your_bot_token_here
DEFAULT_VOICE_CHANNEL_ID=your_voice_channel_id_here
```

### 3. Install Dependensi Python
```bash
pip install -r requirements.txt
```

---

## 🚀 Menjalankan Bot

### Jalankan Lokal / VPS:
```bash
python main.py
# atau
python bot.py
```

### Jalankan di Pterodactyl Panel:
1. Upload seluruh file proyek ke File Manager Pterodactyl.
2. Pastikan file `.env` sudah diisi dengan token bot.
3. Set **Startup Command / App Py File** ke `main.py` (atau `bot.py`).
4. Klik **Start Server**!

---

## 🎵 Daftar Perintah Bot (Prefix Utama: `!` | Alternatif: `m!`, `M!` atau `/` Slash Command)

| Perintah | Slash Command | Deskripsi |
| :--- | :--- | :--- |
| `!p <judul/link>` | `/play` | Memutar lagu/playlist (YouTube & Spotify) + Autocomplete |
| `!join` / `!j` | `/join` | Menghubungkan bot ke Voice Channel |
| `!leave` / `!dc` | `/leave` | Mengeluarkan bot dari Voice Channel |
| `!skip` / `!s` | `/skip` | Melompati lagu (Instant / Vote Skip) |
| `!stop` | `/stop` | Menghentikan lagu & mengosongkan antrean |
| `!pause` / `!resume` | `/pause`, `/resume` | Jeda atau melanjutkan pemutaran musik |
| `!nowplaying` (`!np`)| `/nowplaying` | Detail lagu diputar + progress bar + panel tombol |
| `!queue` / `!q` | `/queue` | Menampilkan antrean lagu dengan paginasi |
| `!seek <mm:ss>` | - | Melompat ke timestamp/detik tertentu |
| `!skipto <nomor>` | - | Melompat langsung ke nomor lagu tertentu |
| `!previous` / `!prev` | - | Memutar ulang lagu sebelumnya dari riwayat DB |
| `!history` | - | Menampilkan 10 lagu terakhir yang diputar |
| `!setchannel` | `/setchannel` | Mengatur Voice Channel 24/7 khusus server (Admin) |
| `!247` | `/247` | Toggle mode stay 24/7 Voice Channel per server (Admin) |
| `!loop` | `/loop` | Mode loop (`off`, `track`, `queue`) |
| `!autoplay` | `/autoplay` | Toggle mode rekomendasi lagu otomatis |
| `!vol <1-150>` | `/volume` | Mengatur volume pemutaran (1-150%) |
| `!lyrics` | - | Mencari & menampilkan lirik lagu |
| `!search <query>` | - | Mencari 5 pilihan lagu via Dropdown Menu |
| `!radio [stasiun]`| - | Memutar radio Live 24/7 (`lofi`, `indonesia`, `chill`) |
| `!help` | `/help` | Menu bantuan 3 halaman interaktif dengan tombol `◀️` `▶️` |
| `!invite` / `!ping` | `/ping` | Informasi bot, ping latency, & statistik |

---

## 🔒 Catatan Keamanan

> **PENTING:** Jangan pernah men-commit file `.env` yang berisi token asli ke publik Git repository! File `.env` secara otomatis telah dikecualikan di file `.gitignore`.

---

## 📄 Lisensi

Proyek ini dilindungi di bawah lisensi MIT.
