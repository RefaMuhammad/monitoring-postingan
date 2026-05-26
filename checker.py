import re
import requests as _requests
from urllib.parse import unquote, urlparse

SOCIAL_DOMAINS = ("facebook.com", "fb.com", "instagram.com")

_PATH_SKIP = {"share", "groups", "g", "v", "p", "watch", "reel",
              "videos", "permalink", "photo", "story"}

DEAD_TITLES = [
    "post tidak tersedia",
    "page not found",
    "content not available",
    "sorry, this page",
    "tidak tersedia",
]

DEAD_KEYWORDS = [
    "post tidak tersedia",
    "tautan mungkin rusak",
    "sorry, this page isn't available",
    "the link you followed may be broken",
    "the page may have been removed",
    "page isn't available",
    "konten ini tidak tersedia saat ini",
    "konten ini tidak tersedia",
    "konten tidak tersedia",
    "buka kabar beranda",
    "go to news feed",
    "this content isn't available right now",
    "this content isn't available",
    "this content is no longer available",
    "this page isn't available",
    "halaman tidak ditemukan",
    "page not found",
    "content not found",
]

def is_social_url(url: str) -> bool:
    return any(d in url for d in SOCIAL_DOMAINS)

def extract_url_id(url: str):
    parsed = urlparse(unquote(url))
    for seg in parsed.path.split("/"):
        if seg and seg.lower() not in _PATH_SKIP and len(seg) >= 6:
            return seg
    return None

def is_redirected_away(original_url: str, final_url: str):
    url_id = extract_url_id(original_url)
    if url_id:
        if url_id in unquote(final_url):
            return False, ""
        return True, f"ID '{url_id}' tidak ditemukan di URL redirect"
    orig  = urlparse(original_url)
    final = urlparse(final_url)
    orig_depth  = len([p for p in orig.path.split("/") if p])
    final_depth = len([p for p in final.path.split("/") if p])
    if orig_depth >= 2 and final_depth <= 1:
        return True, f"Redirect ke root: {final_url[:60]}"
    return False, ""

def _extract_title(body: str) -> str:
    m = re.search(r"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
    return m.group(1).strip().lower() if m else ""

def _check_body(body: str, status_code: int, elapsed: int,
                resp_url: str, original_url: str) -> dict:
    redirected, reason = is_redirected_away(original_url, resp_url)
    if redirected:
        return {"status": "DOWN", "response_ms": elapsed,
                "status_code": status_code, "error": reason}
    title = _extract_title(body)
    for dt in DEAD_TITLES:
        if dt in title:
            return {"status": "DOWN", "response_ms": elapsed,
                    "status_code": status_code,
                    "error": f"Konten tidak ada (title: '{title[:50]}')"}
    body_lower = body.lower()
    for kw in DEAD_KEYWORDS:
        if kw in body_lower:
            return {"status": "DOWN", "response_ms": elapsed,
                    "status_code": status_code,
                    "error": f"Konten tidak ada: '{kw[:35]}'"}
    return {"status": "UP", "response_ms": elapsed,
            "status_code": status_code, "error": None}

# ── requests (non-social) ─────────────────────────────────────────────────────
def check_via_requests(url: str) -> dict:
    import time
    try:
        start   = time.time()
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                          "AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
            "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8",
        }
        resp    = _requests.get(url, timeout=10, allow_redirects=True, headers=headers)
        elapsed = round((time.time() - start) * 1000)
        if resp.status_code >= 400:
            return {"status": "DOWN", "response_ms": elapsed,
                    "status_code": resp.status_code,
                    "error": f"HTTP {resp.status_code}"}
        return _check_body(resp.text, resp.status_code, elapsed, resp.url, url)
    except _requests.exceptions.ConnectionError:
        return {"status": "DOWN", "response_ms": None,
                "status_code": None, "error": "Connection refused"}
    except _requests.exceptions.Timeout:
        return {"status": "DOWN", "response_ms": None,
                "status_code": None, "error": "Timeout"}
    except Exception as e:
        return {"status": "DOWN", "response_ms": None,
                "status_code": None, "error": str(e)[:80]}

# ── Playwright (FB/IG) ────────────────────────────────────────────────────────
def _playwright_worker(url: str, result_holder: list):
    import asyncio, sys, time
    try:
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
        start = time.time()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                           "AppleWebKit/537.36 Chrome/124.0 Safari/537.36",
                locale="id-ID",
                java_script_enabled=True,
            )
            page = ctx.new_page()
            try:
                resp = page.goto(url, wait_until="domcontentloaded", timeout=25000)
                page.wait_for_timeout(2500)
                elapsed   = round((time.time() - start) * 1000)
                status    = resp.status if resp else 0
                final_url = page.url
                body      = page.content()
                browser.close()
                if status >= 400:
                    result_holder.append({"status": "DOWN", "response_ms": elapsed,
                                          "status_code": status,
                                          "error": f"HTTP {status}"})
                else:
                    result_holder.append(
                        _check_body(body, status, elapsed, final_url, url))
            except PWTimeout:
                browser.close()
                elapsed = round((time.time() - start) * 1000)
                result_holder.append({"status": "DOWN", "response_ms": elapsed,
                                      "status_code": None,
                                      "error": "Timeout (Playwright)"})
    except ImportError:
        result_holder.append({"status": "UNKNOWN", "response_ms": None,
                              "status_code": None,
                              "error": "Playwright tidak terinstall"})
    except Exception as e:
        import traceback
        full_tb = traceback.format_exc()
        with open("playwright_error.log", "a", encoding="utf-8") as f:
            f.write(f"\n=== {url} ===\n{full_tb}\n")
        err = full_tb.strip().split("\n")[-1]
        result_holder.append({"status": "DOWN", "response_ms": None,
                              "status_code": None,
                              "error": f"Playwright error: {err[:100]}"})

def check_via_playwright(url: str) -> dict:
    import threading
    result_holder = []
    t = threading.Thread(target=_playwright_worker, args=(url, result_holder), daemon=True)
    t.start()
    t.join(timeout=35)
    if result_holder:
        return result_holder[0]
    return {"status": "DOWN", "response_ms": None,
            "status_code": None, "error": "Thread timeout"}

# ── Router utama ──────────────────────────────────────────────────────────────
def check_url(url: str) -> dict:
    if is_social_url(url):
        return check_via_playwright(url)
    return check_via_requests(url)
