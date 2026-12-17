# KlipBox

Web app downloader video, foto, carousel, dan audio MP3 dari konten publik **TikTok, YouTube, Facebook, X (Twitter), dan Instagram**.

## Fitur

- **TikTok**: Video tanpa watermark, audio MP3, dan photo slideshow (bisa pilih foto satuan atau unduh semua sebagai ZIP).
- **YouTube**: Video HD/SD (merge otomatis via FFmpeg), Shorts, audio MP3, thumbnail resolusi tertinggi, dan gambar Community Post.
- **Facebook**: Video publik, Reels, Watch, dan foto postingan publik.
- **X (Twitter)**: Video multi-bitrate, GIF, dan tweet multi-foto resolusi asli.
- **Instagram**: Video Reels, foto tunggal, dan carousel publik (`instagram.com` dan `instagr.am`).
- **Progress Real-time**: Antrean download menggunakan Server-Sent Events (SSE) dengan kecepatan transfer dan ETA.

## Prasyarat

- **Python 3.12** (dikelola dengan `uv`)
- **Node.js 20+**
- **FFmpeg** tersedia di `PATH`

## Menjalankan Secara Lokal

### 1. Setup Backend

```powershell
cd D:\video-downloader\backend
uv venv --python 3.12
uv pip install -e ".[dev]"
```

### 2. Setup Frontend

```powershell
cd D:\video-downloader\frontend
npm install
```

### 3. Jalankan Aplikasi

Gunakan launcher satu langkah dari root proyek:

```powershell
cd D:\video-downloader
.\start.ps1
```

Lalu buka `http://localhost:5173`.

## Menjalankan Test

```powershell
# Backend unit & API tests
cd D:\video-downloader\backend
.\.venv\Scripts\pytest -v

# Frontend typecheck & production build
cd D:\video-downloader\frontend
npm run check
npm run build
```

## Panduan Deploy (Hybrid)

Frontend Svelte berjalan sebagai aplikasi statis di **Vercel**, sedangkan backend FastAPI membutuhkan container yang memiliki `ffmpeg`, `yt-dlp`, dan `gallery-dl` (misalnya Railway, Render, Fly.io, atau VPS).

1. **Backend (Container)**: Deploy folder `backend/` menggunakan `backend/Dockerfile`, lalu atur environment variable `CORS_ORIGINS` ke domain Vercel Anda (misal `https://klipbox.vercel.app`).
2. **Frontend (Vercel)**: Hubungkan folder `frontend/` ke Vercel (`frontend/vercel.json` sudah disiapkan), lalu isi environment variable `VITE_API_BASE_URL` dengan URL backend Anda.
