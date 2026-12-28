# KNIGHTDL

A sleek, local video and audio (MP3) downloader powered by **FastAPI**, **yt-dlp**, and **FFmpeg**. Runs locally as a standalone desktop-style web app with zero ads, zero tracking, and real-time download progress.

## Features
- **Universal URL Support:** Paste any link from YouTube, TikTok, Instagram, X, SoundCloud, Vimeo, and 1,000+ `yt-dlp`-supported sites to automatically fetch thumbnail, title, duration, and formats.
- **Video & Audio Modes:**
  - **Video (MP4 / MKV):** Choose from available resolutions (4K, 1440p, 1080p, 720p, 480p, 360p) with automatic FFmpeg best-video + best-audio merging.
  - **Audio Only (MP3):** Extract MP3 at `320`, `256`, `192`, or `128 kbps` with embedded metadata and cover art.
- **Live Queue & High-Speed Downloads:** Concurrent queue with real-time SSE progress bar, download speed, ETA, file size, 12 concurrent fragment downloads, and 10 MB chunked HTTP requests to bypass single-stream throttling.
- **Download History:** Persistent local history with quick **Open** and **Folder** buttons.
- **Desktop Mode:** Launches in a clean standalone app window (`--app` mode) with a silent Windows Desktop shortcut and one-click in-app `yt-dlp` updater.

## Project Structure
```text
KNIGHTDL/
├── app.py                     # FastAPI backend (yt-dlp + FFmpeg + SSE queue)
├── launcher.py                # Standalone desktop window launcher
├── start.bat                  # One-click setup & launch (Windows)
├── requirements.txt           # Python dependencies
├── static/
│   ├── index.html             # Modern dark glassmorphism UI
│   └── knightdl.ico           # Custom desktop & browser icon
├── scripts/
│   ├── KNIGHTDL_Silent.vbs    # Silent Windows launcher (no console)
│   ├── install_desktop_shortcut.bat
│   └── release_to_github.bat
├── CHANGELOG.md
├── LICENSE
└── .gitignore
```

## Requirements
- **Python 3.10+**
- **FFmpeg** available in system `PATH`

On Windows 11:
```powershell
winget install Python.Python.3.12
winget install Gyan.FFmpeg
```

## Quick Start (Windows)
1. Double-click **`start.bat`** — creates `.venv`, installs dependencies, and opens KNIGHTDL in a standalone desktop window.
2. *(Optional)* Run **`scripts\install_desktop_shortcut.bat`** to place a **KNIGHTDL** icon on your Desktop that launches silently with no console window.

## Manual Launch (Windows / macOS / Linux)
```bash
python -m venv .venv
# Windows: .\.venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python launcher.py
```

## Tech Stack
- **Backend:** Python, FastAPI, Uvicorn, `yt-dlp`, `FFmpeg`
- **Frontend:** Tailwind CSS, Inter, Vanilla JS, Server-Sent Events (SSE)

## License
MIT — see `LICENSE`.
