import json
import os
from datetime import datetime
import pytz

WIB = pytz.timezone("Asia/Jakarta")
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
# Railway & Docker: simpan data di /app/data, fallback ke folder lokal
DATA_DIR   = os.environ.get("DATA_DIR", os.path.join(BASE_DIR, "data"))
URLS_FILE  = os.path.join(DATA_DIR, "urls.json")
LOGS_FILE  = os.path.join(DATA_DIR, "logs.txt")
MAX_LOGS   = 500

# Pastikan DATA_DIR adalah folder, bukan file
if os.path.exists(DATA_DIR) and not os.path.isdir(DATA_DIR):
    os.remove(DATA_DIR)
os.makedirs(DATA_DIR, exist_ok=True)

# ── URLs ──────────────────────────────────────────────────────────────────────
def load_urls() -> list[dict]:
    if not os.path.exists(URLS_FILE):
        return []
    with open(URLS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_urls(urls: list[dict]):
    with open(URLS_FILE, "w", encoding="utf-8") as f:
        json.dump(urls, f, ensure_ascii=False, indent=2)

def add_url(url: str) -> dict:
    urls = load_urls()
    # Cek duplikat
    if any(u["url"] == url for u in urls):
        return None
    entry = {"id": _gen_id(), "url": url, "status": None, "last_check": None,
             "response_ms": None, "error": None}
    urls.append(entry)
    save_urls(urls)
    return entry

def remove_url(url_id: str):
    urls = load_urls()
    urls = [u for u in urls if u["id"] != url_id]
    save_urls(urls)

def update_url_status(url_id: str, status: str, response_ms, error: str):
    urls = load_urls()
    now  = datetime.now(pytz.utc).astimezone(WIB).strftime("%Y-%m-%d %H:%M:%S")
    for u in urls:
        if u["id"] == url_id:
            u["status"]      = status
            u["last_check"]  = now
            u["response_ms"] = response_ms
            u["error"]       = error
            break
    save_urls(urls)

def _gen_id() -> str:
    import uuid
    return uuid.uuid4().hex[:8]

# ── Logs ──────────────────────────────────────────────────────────────────────
def append_log(entries: list[dict]):
    with open(LOGS_FILE, "a", encoding="utf-8") as f:
        for e in entries:
            f.write(f'{e["datetime"]} WIB : {e["url"]} : {e["status"]}\n')
    _trim_logs()

def load_logs(limit: int = 200) -> list[str]:
    if not os.path.exists(LOGS_FILE):
        return []
    with open(LOGS_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()
    return [l.strip() for l in reversed(lines) if l.strip()][:limit]

def _trim_logs():
    if not os.path.exists(LOGS_FILE):
        return
    with open(LOGS_FILE, "r", encoding="utf-8") as f:
        lines = f.readlines()
    if len(lines) > MAX_LOGS:
        with open(LOGS_FILE, "w", encoding="utf-8") as f:
            f.writelines(lines[-MAX_LOGS:])