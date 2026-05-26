import asyncio
import threading
import datetime
import pytz
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

import storage
import checker

WIB = pytz.timezone("Asia/Jakarta")

def now_wib():
    return datetime.datetime.now(pytz.utc).astimezone(WIB)

# ── Background checker ────────────────────────────────────────────────────────
check_interval = 30 * 60  # detik, default 10 menit
_stop_event    = threading.Event()
_config        = {"interval": 1800}  # detik

def _run_all_checks():
    urls = storage.load_urls()
    log_entries = []
    for u in urls:
        result = checker.check_url(u["url"])
        storage.update_url_status(
            u["id"],
            result["status"],
            result.get("response_ms"),
            result.get("error"),
        )
        log_entries.append({
            "datetime": now_wib().strftime("%Y-%m-%d %H:%M:%S"),
            "url":      u["url"],
            "status":   result["status"],
        })
    if log_entries:
        storage.append_log(log_entries)

def _background_loop():
    while not _stop_event.is_set():
        _run_all_checks()
        # Tunggu interval, tapi cek _stop_event tiap detik
        for _ in range(_config["interval"]):
            if _stop_event.is_set():
                break
            _stop_event.wait(1)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start background thread saat app start
    t = threading.Thread(target=_background_loop, daemon=True)
    t.start()
    yield
    _stop_event.set()

app = FastAPI(lifespan=lifespan)

# ── API Routes ────────────────────────────────────────────────────────────────

@app.get("/api/urls")
def get_urls():
    return storage.load_urls()

class AddUrlRequest(BaseModel):
    url: str

@app.post("/api/urls")
def add_url(body: AddUrlRequest):
    url = body.url.strip()
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    entry = storage.add_url(url)
    if entry is None:
        raise HTTPException(status_code=400, detail="URL sudah ada")
    return entry

@app.delete("/api/urls/{url_id}")
def delete_url(url_id: str):
    storage.remove_url(url_id)
    return {"ok": True}

@app.post("/api/check")
def check_now():
    """Trigger manual check di background thread."""
    t = threading.Thread(target=_run_all_checks, daemon=True)
    t.start()
    return {"ok": True, "message": "Pengecekan dimulai"}

@app.get("/api/logs")
def get_logs(limit: int = 200):
    return {"logs": storage.load_logs(limit)}

@app.get("/api/config")
def get_config():
    return {"interval": _config["interval"]}

class SetConfigRequest(BaseModel):
    interval: int  # detik

@app.post("/api/config")
def set_config(body: SetConfigRequest):
    if body.interval < 60:
        raise HTTPException(status_code=400, detail="Interval minimal 60 detik")
    _config["interval"] = body.interval
    return {"ok": True, "interval": _config["interval"]}

@app.get("/api/time")
def get_time():
    now = now_wib()
    return {"datetime": now.strftime("%Y-%m-%d %H:%M:%S"), "timezone": "WIB"}

# ── Serve static frontend ─────────────────────────────────────────────────────
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def index():
    return FileResponse("static/index.html")
