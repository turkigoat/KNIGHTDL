import asyncio
from contextlib import asynccontextmanager
import json
import os
import signal
import shutil
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import yt_dlp

try:
    import truststore
    truststore.inject_into_ssl()
except Exception:
    pass

# --- Paths & Storage (supports both source & PyInstaller .exe) ---
APP_VERSION = "1.0.2"
IS_FROZEN = getattr(sys, "frozen", False)
BASE_DIR = Path(sys.executable).resolve().parent if IS_FROZEN else Path(__file__).resolve().parent
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", str(BASE_DIR)))
STATIC_DIR = RESOURCE_DIR / "static"
DATA_DIR = (
    Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "KNIGHTDL"
    if IS_FROZEN
    else BASE_DIR
)
DEFAULT_DOWNLOADS_DIR = (Path.home() / "Downloads" / "KNIGHTDL") if IS_FROZEN else (BASE_DIR / "downloads")
HISTORY_FILE = DATA_DIR / "history.json"
SETTINGS_FILE = DATA_DIR / "settings.json"

DATA_DIR.mkdir(parents=True, exist_ok=True)
DEFAULT_DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)


def find_ffmpeg() -> Optional[str]:
    candidates = [
        RESOURCE_DIR / "ffmpeg.exe",
        RESOURCE_DIR / "bin" / "ffmpeg.exe",
        BASE_DIR / "ffmpeg.exe",
        BASE_DIR / "bin" / "ffmpeg.exe",
    ]
    for c in candidates:
        if c.exists():
            return str(c.parent)
    which = shutil.which("ffmpeg")
    if which:
        return str(Path(which).parent)
    return None

# --- Concurrency & State ---
MAX_CONCURRENT_DOWNLOADS = 3
executor = ThreadPoolExecutor(max_workers=MAX_CONCURRENT_DOWNLOADS)
state_lock = threading.Lock()
jobs: Dict[str, Dict[str, Any]] = {}
cancel_flags: Dict[str, threading.Event] = {}
sse_subscribers: List[asyncio.Queue] = []
main_loop: Optional[asyncio.AbstractEventLoop] = None


def load_settings() -> Dict[str, Any]:
    if SETTINGS_FILE.exists():
        try:
            data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
        except Exception:
            pass
    return {"downloads_dir": str(DEFAULT_DOWNLOADS_DIR)}


def save_settings(data: Dict[str, Any]) -> None:
    SETTINGS_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def get_downloads_dir() -> Path:
    d = Path(load_settings().get("downloads_dir") or str(DEFAULT_DOWNLOADS_DIR))
    d.mkdir(parents=True, exist_ok=True)
    return d


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global main_loop
    main_loop = asyncio.get_running_loop()
    yield
    executor.shutdown(wait=False, cancel_futures=True)


app = FastAPI(title="KNIGHTDL — Local Media Downloader", version=APP_VERSION, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Models ---
class InfoRequest(BaseModel):
    url: str


class DownloadRequest(BaseModel):
    url: str
    mode: str = "video"          # "video" or "audio"
    resolution: str = "1080"     # "2160", "1440", "1080", "720", "480", "360", "best"
    container: str = "mp4"       # "mp4" or "mkv"
    bitrate: str = "320"         # "320", "256", "192", "128"
    title: Optional[str] = None
    thumbnail: Optional[str] = None


class PathRequest(BaseModel):
    path: str


# --- Helpers ---
def load_history() -> List[Dict[str, Any]]:
    if not HISTORY_FILE.exists():
        return []
    try:
        return json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_history(items: List[Dict[str, Any]]) -> None:
    HISTORY_FILE.write_text(
        json.dumps(items[:100], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def add_to_history(entry: Dict[str, Any]) -> None:
    with state_lock:
        items = load_history()
        items.insert(0, entry)
        save_history(items)


def format_bytes(num: Optional[float]) -> str:
    if not num or num <= 0:
        return "—"
    units = ["B", "KB", "MB", "GB", "TB"]
    val = float(num)
    for unit in units:
        if val < 1024.0:
            return f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} PB"


def format_speed(bps: Optional[float]) -> str:
    if not bps or bps <= 0:
        return "—"
    return f"{format_bytes(bps)}/s"


def format_eta(seconds: Optional[float]) -> str:
    if seconds is None or seconds < 0:
        return "—"
    s = int(seconds)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h:d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def format_duration(seconds: Optional[float]) -> str:
    if not seconds:
        return "—"
    return format_eta(seconds)


def broadcast_state() -> None:
    with state_lock:
        snapshot = list(jobs.values())
    payload = json.dumps({"queue": snapshot}, ensure_ascii=False)
    if main_loop and main_loop.is_running():
        for q in list(sse_subscribers):
            main_loop.call_soon_threadsafe(q.put_nowait, payload)


class CancelledDownload(Exception):
    pass


def run_download_job(job_id: str, req: DownloadRequest) -> None:
    cancel_event = cancel_flags[job_id]
    final_filepath: Optional[str] = None
    last_emit = 0.0
    downloads_dir = get_downloads_dir()

    def update_job(**kwargs: Any) -> None:
        with state_lock:
            if job_id in jobs:
                jobs[job_id].update(kwargs)
        broadcast_state()

    def progress_hook(d: Dict[str, Any]) -> None:
        nonlocal final_filepath, last_emit
        if cancel_event.is_set():
            raise CancelledDownload("Cancelled by user")

        status = d.get("status")
        if status == "downloading":
            now = time.monotonic()
            if now - last_emit < 0.15:
                return
            last_emit = now

            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            pct = (downloaded / total * 100.0) if total > 0 else 0.0
            pct = min(max(pct, 0.0), 99.5)

            update_job(
                status="downloading",
                progress=round(pct, 1),
                speed=format_speed(d.get("speed")),
                eta=format_eta(d.get("eta")),
                size_text=f"{format_bytes(downloaded)} / {format_bytes(total)}" if total else format_bytes(downloaded),
            )
        elif status == "finished":
            final_filepath = d.get("filename")
            update_job(
                status="processing",
                progress=99.0,
                speed="FFmpeg",
                eta="00:00",
            )

    def postprocessor_hook(d: Dict[str, Any]) -> None:
        nonlocal final_filepath
        if d.get("status") == "finished":
            info = d.get("info_dict") or {}
            fp = info.get("filepath") or info.get("_filename")
            if fp and Path(fp).exists():
                final_filepath = fp

    update_job(status="starting", progress=0.0, speed="—", eta="—")

    outtmpl = str(downloads_dir / "%(title).120B [%(id)s].%(ext)s")
    ydl_opts: Dict[str, Any] = {
        "outtmpl": outtmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [progress_hook],
        "postprocessor_hooks": [postprocessor_hook],
        "concurrent_fragment_downloads": 12,
        "http_chunk_size": 10 * 1024 * 1024,
        "buffersize": 1024 * 1024,
        "retries": 10,
        "fragment_retries": 10,
        "file_access_retries": 5,
        "socket_timeout": 30,
        "windowsfilenames": True,
        "nocheckcertificate": True,
    }
    ff_dir = find_ffmpeg()
    if ff_dir:
        ydl_opts["ffmpeg_location"] = ff_dir

    if req.mode == "audio":
        ydl_opts.update(
            {
                "format": "bestaudio/best",
                "writethumbnail": True,
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": str(req.bitrate),
                    },
                    {"key": "FFmpegMetadata", "add_metadata": True},
                    {"key": "EmbedThumbnail"},
                ],
            }
        )
        quality_label = f"MP3 {req.bitrate}kbps"
    else:
        container = req.container.lower() if req.container.lower() in ("mp4", "mkv") else "mp4"
        if req.resolution == "best" or not req.resolution.isdigit():
            fmt = "bv*+ba/b"
            res_label = "Best"
        else:
            h = int(req.resolution)
            if container == "mp4":
                fmt = f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/bv*[height<={h}]+ba/b[height<={h}]/best"
            else:
                fmt = f"bv*[height<={h}]+ba/b[height<={h}]/best"
            res_label = "4K" if h >= 2160 else f"{h}p"

        ydl_opts.update(
            {
                "format": fmt,
                "merge_output_format": container,
                "postprocessors": [
                    {"key": "FFmpegMetadata", "add_metadata": True},
                ],
            }
        )
        quality_label = f"{container.upper()} {res_label}"

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(req.url, download=True)
            if not final_filepath:
                req_downloads = info.get("requested_downloads") or []
                if req_downloads and req_downloads[0].get("filepath"):
                    final_filepath = req_downloads[0]["filepath"]
                else:
                    prepared = Path(ydl.prepare_filename(info))
                    if req.mode == "audio":
                        candidate = prepared.with_suffix(".mp3")
                        final_filepath = str(candidate if candidate.exists() else prepared)
                    else:
                        candidate = prepared.with_suffix(f".{req.container.lower()}")
                        final_filepath = str(candidate if candidate.exists() else prepared)

        file_size = Path(final_filepath).stat().st_size if final_filepath and Path(final_filepath).exists() else 0
        title = info.get("title") or req.title or "Untitled Media"
        thumb = info.get("thumbnail") or req.thumbnail or ""

        update_job(
            title=title,
            thumbnail=thumb,
            status="completed",
            progress=100.0,
            speed="Done",
            eta="00:00",
            size_text=format_bytes(file_size),
            filepath=final_filepath,
        )

        add_to_history(
            {
                "id": job_id,
                "title": title,
                "thumbnail": thumb,
                "url": req.url,
                "mode": req.mode,
                "quality": quality_label,
                "size": format_bytes(file_size),
                "filepath": final_filepath,
                "completed_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        )
    except CancelledDownload:
        update_job(status="cancelled", speed="—", eta="—")
        for part in downloads_dir.glob("*.part"):
            try:
                part.unlink(missing_ok=True)
            except Exception:
                pass
    except Exception as exc:
        update_job(status="error", error=str(exc), speed="—", eta="—")


# --- API Routes ---
@app.get("/api/health")
async def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "version": APP_VERSION,
        "frozen": IS_FROZEN,
        "ffmpeg": find_ffmpeg() is not None,
        "yt_dlp_version": yt_dlp.version.__version__,
        "downloads_dir": str(get_downloads_dir()),
    }


@app.post("/api/update-ytdlp")
async def update_ytdlp() -> Dict[str, Any]:
    if IS_FROZEN:
        raise HTTPException(
            status_code=400,
            detail="You are running the standalone KNIGHTDL.exe build. Download the newest release from GitHub to update yt-dlp.",
        )

    def _upgrade() -> str:
        res = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--upgrade", "yt-dlp"],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if res.returncode != 0:
            raise RuntimeError(res.stderr.strip() or res.stdout.strip() or "pip upgrade failed")
        return res.stdout.strip()

    try:
        out = await asyncio.to_thread(_upgrade)
        return {"ok": True, "message": "yt-dlp updated. Restart KNIGHTDL to use the newest version.", "output": out[-300:]}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Update failed: {exc}")


@app.post("/api/shutdown")
async def shutdown_app() -> Dict[str, Any]:
    def _stop() -> None:
        time.sleep(0.35)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=_stop, daemon=True).start()
    return {"ok": True}


@app.post("/api/info")
async def fetch_info(req: InfoRequest) -> Dict[str, Any]:
    url = req.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="Please provide a valid URL.")

    def _extract() -> Dict[str, Any]:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "noplaylist": True,
            "skip_download": True,
            "nocheckcertificate": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)

        heights = set()
        for f in info.get("formats") or []:
            h = f.get("height")
            vcodec = f.get("vcodec")
            if h and vcodec and vcodec != "none":
                heights.add(int(h))

        standard = [2160, 1440, 1080, 720, 480, 360]
        available_res = []
        max_h = max(heights) if heights else 0
        for s in standard:
            if any(abs(h - s) <= 40 or h == s for h in heights) or (max_h >= s and s in heights):
                label = "4K (2160p)" if s == 2160 else ("2K (1440p)" if s == 1440 else f"{s}p")
                available_res.append({"value": str(s), "label": label})

        if not available_res:
            available_res = [{"value": "best", "label": "Best Available"}]

        return {
            "title": info.get("title") or "Untitled Media",
            "thumbnail": info.get("thumbnail") or "",
            "duration": format_duration(info.get("duration")),
            "uploader": info.get("uploader") or info.get("channel") or "",
            "extractor": info.get("extractor_key") or "Web",
            "webpage_url": info.get("webpage_url") or url,
            "resolutions": available_res,
            "bitrates": [
                {"value": "320", "label": "320 kbps"},
                {"value": "256", "label": "256 kbps"},
                {"value": "192", "label": "192 kbps"},
                {"value": "128", "label": "128 kbps"},
            ],
        }

    try:
        return await asyncio.to_thread(_extract)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not fetch media info: {exc}")


@app.post("/api/download")
async def start_download(req: DownloadRequest) -> Dict[str, Any]:
    url = req.url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="URL is required.")

    job_id = str(uuid.uuid4())[:8]
    if req.mode == "audio":
        q_label = f"MP3 • {req.bitrate}kbps"
    else:
        r_label = "4K" if req.resolution == "2160" else ("Best" if req.resolution == "best" else f"{req.resolution}p")
        q_label = f"{req.container.upper()} • {r_label}"

    job = {
        "id": job_id,
        "url": url,
        "title": req.title or url,
        "thumbnail": req.thumbnail or "",
        "mode": req.mode,
        "quality": q_label,
        "status": "queued",
        "progress": 0.0,
        "speed": "—",
        "eta": "—",
        "size_text": "Waiting...",
        "filepath": None,
        "error": None,
    }
    with state_lock:
        jobs[job_id] = job
        cancel_flags[job_id] = threading.Event()

    broadcast_state()
    executor.submit(run_download_job, job_id, req)
    return {"id": job_id, "job": job}


@app.post("/api/cancel/{job_id}")
async def cancel_job(job_id: str) -> Dict[str, Any]:
    with state_lock:
        ev = cancel_flags.get(job_id)
        if ev:
            ev.set()
        if job_id in jobs and jobs[job_id]["status"] in ("queued", "starting"):
            jobs[job_id]["status"] = "cancelled"
    broadcast_state()
    return {"ok": True}


@app.delete("/api/queue/{job_id}")
async def remove_from_queue(job_id: str) -> Dict[str, Any]:
    with state_lock:
        ev = cancel_flags.get(job_id)
        if ev:
            ev.set()
        jobs.pop(job_id, None)
        cancel_flags.pop(job_id, None)
    broadcast_state()
    return {"ok": True}


@app.get("/api/queue")
async def get_queue() -> Dict[str, Any]:
    with state_lock:
        return {"queue": list(jobs.values())}


@app.get("/api/events")
async def sse_events():
    q: asyncio.Queue = asyncio.Queue()
    sse_subscribers.append(q)

    async def event_stream():
        try:
            with state_lock:
                initial = json.dumps({"queue": list(jobs.values())}, ensure_ascii=False)
            yield f"data: {initial}\n\n"
            while True:
                try:
                    data = await asyncio.wait_for(q.get(), timeout=20.0)
                    yield f"data: {data}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            if q in sse_subscribers:
                sse_subscribers.remove(q)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/api/history")
async def get_history() -> Dict[str, Any]:
    return {"history": load_history()}


@app.delete("/api/history/{item_id}")
async def delete_history_item(item_id: str) -> Dict[str, Any]:
    with state_lock:
        items = [x for x in load_history() if x.get("id") != item_id]
        save_history(items)
    return {"ok": True}


@app.delete("/api/history")
async def clear_history() -> Dict[str, Any]:
    with state_lock:
        save_history([])
    return {"ok": True}


@app.post("/api/open-file")
async def open_file(req: PathRequest) -> Dict[str, Any]:
    p = Path(req.path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="File no longer exists on disk.")
    try:
        if sys.platform == "win32":
            os.startfile(str(p))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
        else:
            subprocess.Popen(["xdg-open", str(p)])
        return {"ok": True}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/open-folder")
async def open_folder(req: PathRequest) -> Dict[str, Any]:
    p = Path(req.path)
    target = p if p.exists() else get_downloads_dir()
    try:
        if sys.platform == "win32":
            if target.is_file():
                subprocess.Popen(["explorer", f"/select,{target}"])
            else:
                os.startfile(str(target))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", str(target)])
        else:
            subprocess.Popen(["xdg-open", str(target.parent if target.is_file() else target)])
        return {"ok": True}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index():
    return FileResponse(str(STATIC_DIR / "index.html"))
