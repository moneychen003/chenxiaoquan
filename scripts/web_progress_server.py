#!/usr/bin/env python3
import os, json, glob
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

P = Path(__file__).resolve().parent.parent
T = 1208
D = P / "downloads"
L = P / "logs" / "download_daemon.out"
S = P / "metadata" / "download_state.json"
PL = P / "metadata" / "playlist.txt"
SH = P / "metadata" / "shorts.txt"
W = P / "web"

def lj(p):
    if p.exists():
        try:
            with open(p, "r", encoding="utf-8") as f: return json.load(f)
        except: pass
    return {}

def pp(pth):
    items = []
    if pth.exists():
        with open(pth, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    parts = line.split("|")
                    items.append({"id": parts[0].split("v=")[-1].split("&")[0], "title": parts[1] if len(parts) > 1 else "Unknown"})
    return items

def gp():
    mp3 = glob.glob(str(D / "**" / "*.mp3"), recursive=True)
    done = len(mp3)
    lt = []
    if L.exists():
        try:
            with open(L, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
                lt = [l.rstrip() for l in lines[-20:]]
        except: pass
    err = any("Sign in to confirm" in l for l in lt)
    rf = []
    try:
        ft = [(os.path.getmtime(f), os.path.basename(f)) for f in mp3]
        ft.sort(reverse=True)
        rf = [n for _, n in ft[:10]]
    except: pass
    return {"total": T, "done": done, "remain": T - done, "pct": round(done * 100 / T, 1),
            "status": "⚠️ bot 检测错误" if err else "✅ 正常下载中", "log_tail": lt, "recent_files": rf}

def gs():
    st = lj(S)
    rows = []
    for item in pp(PL) + pp(SH):
        v = item["id"]
        s = st.get(v, {})
        rows.append({"id": v, "title": item["title"], "status": s.get("status", "pending"),
                     "pct": s.get("pct", 0.0), "speed": s.get("speed", ""), "eta": s.get("eta", ""),
                     "error": s.get("error", "")})
    return rows

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=W, **k)
    def do_GET(self):
        if self.path == "/api/progress":
            b = json.dumps(gp(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if self.path == "/api/state":
            b = json.dumps(gs(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if self.path == "/":
            self.path = "/index.html"
        return super().do_GET()
    def log_message(self, f, *a): pass

if __name__ == "__main__":
    srv = HTTPServer(("0.0.0.0", 8765), H)
    print("🚀 http://localhost:8765")
    srv.serve_forever()
