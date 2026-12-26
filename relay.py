"""Authenticated translation and a rate-limited public feed of Radar titles."""
import functools
import hmac
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ.get("TRANSLATE_TOKEN", "").strip()
CJK = re.compile(r"[\u4e00-\u9fff]")
# Limits apply to the whole process, independent of proxy headers.
lock = threading.Lock()
slots = threading.BoundedSemaphore(4)
feed_lock = threading.Lock()
feed = (0, b"")
requests = {"translate": deque(), "feed": deque()}


def allow(kind):
    with lock:
        now = time.monotonic()
        history = requests[kind]
        while history and now - history[0] >= 60:
            history.popleft()
        if len(history) >= (30 if kind == "translate" else 120):
            return False
        history.append(now)
        return True


def translate(text):
    if not text or CJK.search(text):
        return text
    query = urllib.parse.urlencode(dict(client="gtx", sl="auto", tl="zh-CN", dt="t", q=text))
    url = "https://translate.googleapis.com/translate_a/single?" + query
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=5) as response:
        data = json.loads(response.read(262144))
    return "".join(part[0] for part in data[0] if part and part[0]).strip() or text


# Only public RSS titles may be cached. Never store submitted queries.
translate_title = functools.lru_cache(maxsize=1024)(translate)


def rss():
    global feed
    with feed_lock:
        if time.monotonic() < feed[0]:
            return feed[1]
        with urllib.request.urlopen("http://127.0.0.1:8789/api/rss?preset=all", timeout=10) as r:
            raw = r.read(4194305)
        if len(raw) > 4194304:
            raise ValueError("Feed too large")
        root = ET.fromstring(raw)
        deadline = time.monotonic() + 20
        for title in root.iterfind(".//item/title"):
            if time.monotonic() >= deadline:
                break
            if title.text and len(title.text) <= 1500:
                try:
                    title.text = translate_title(title.text.strip())
                except (ValueError, OSError, IndexError, TypeError, KeyError):
                    break  # Serve original titles when translation is unavailable.
        body = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        feed = (time.monotonic() + 120, body)
        return body


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body=b"", mime="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(body)))
        if status == 401:
            self.send_header("WWW-Authenticate", "Bearer")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        if path == "/tr/translate":
            if len(TOKEN) < 32 or not TOKEN.isascii() or not TOKEN.isprintable():
                return self.reply(503)
            auth = self.headers.get("Authorization", "")
            if not auth.isascii() or not hmac.compare_digest(auth, "Bearer " + TOKEN):
                return self.reply(401)
            values = urllib.parse.parse_qs(query).get("q", [])
            if len(values) != 1 or not 0 < len(values[0].strip()) <= 1500:
                return self.reply(400)
            kind = "translate"
        elif path == "/tr/radar-zh.xml":
            kind = "feed"
        else:
            return self.reply(404)
        if not allow(kind) or not slots.acquire(blocking=False):
            return self.reply(429)
        try:
            if kind == "translate":
                body = json.dumps({"zh": translate(values[0].strip())}).encode()
                mime = "application/json"
            else:
                body, mime = rss(), "application/rss+xml"
        except Exception:
            return self.reply(502)
        finally:
            slots.release()
        self.reply(200, body, mime)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8790), Handler).serve_forever()
