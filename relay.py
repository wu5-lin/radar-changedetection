#!/usr/bin/env python3
"""Translation relay: free Google Translate endpoint (no key, no quota account).
Endpoints (behind Caddy /tr/):
  GET /tr/translate?q=TEXT        -> {"zh": "..."}
  GET /tr/radar-zh.xml            -> radar RSS with titles translated to Chinese (cached)
Chinese text is passed through untouched. Cache in /data/translate-cache.json.
"""
import json, os, re, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

CACHE_FILE = "/data/translate-cache.json"
CJK = re.compile(r"[\u4e00-\u9fff]")
cache = {}
try:
    with open(CACHE_FILE) as f:
        cache = json.load(f)
except Exception:
    cache = {}

def save_cache():
    try:
        tmp = CACHE_FILE + ".tmp"
        with open(tmp, "w") as f:
            json.dump(cache, f, ensure_ascii=False)
        os.replace(tmp, CACHE_FILE)
    except Exception:
        pass

def translate(text):
    text = (text or "").strip()
    if not text or CJK.search(text):
        return text
    if text in cache:
        return cache[text]
    q = urllib.parse.quote(text[:1500])
    url = ("https://translate.googleapis.com/translate_a/single"
           "?client=gtx&sl=auto&tl=zh-CN&dt=t&q=" + q)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read().decode())
    zh = "".join(seg[0] for seg in data[0] if seg and seg[0]).strip() or text
    cache[text] = zh
    if len(cache) % 20 == 0:
        save_cache()
    return zh

class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass
    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        try:
            if u.path.endswith("/translate"):
                q = urllib.parse.parse_qs(u.query).get("q", [""])[0]
                body = json.dumps({"zh": translate(q)}, ensure_ascii=False).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(body)
            elif u.path.endswith("/radar-zh.xml"):
                req = urllib.request.Request(
                    "http://127.0.0.1:8789/api/rss?preset=all",
                    headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=20) as r:
                    raw = r.read()
                root = ET.fromstring(raw)
                for item in root.iter("item"):
                    t = item.find("title")
                    if t is not None and t.text:
                        try:
                            t.text = translate(t.text)
                        except Exception:
                            pass
                save_cache()
                body = ET.tostring(root, encoding="utf-8", xml_declaration=True)
                self.send_response(200)
                self.send_header("Content-Type", "application/rss+xml; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
            else:
                self.send_response(404); self.end_headers()
        except Exception as e:
            self.send_response(502)
            self.end_headers()
            self.wfile.write(str(e).encode())

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8790), H).serve_forever()
