#!/usr/bin/env python3
import os, json, glob, subprocess
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

P = Path(__file__).resolve().parent.parent
W = P / "web"
L = P / "logs" / "annotate_daemon.out"
RAW_DIR = P / "transcripts" / "raw"
ANN_DIR = P / "transcripts" / "annotated"

def get_progress():
    total = len(list(RAW_DIR.glob("*.txt"))) if RAW_DIR.exists() else 0
    done = len(list(ANN_DIR.glob("*.md"))) if ANN_DIR.exists() else 0
    remain = total - done
    pct = round(done * 100 / total, 1) if total else 0.0
    
    log_tail = []
    if L.exists():
        try:
            with open(L, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
                log_tail = [l.rstrip() for l in lines[-30:]]
        except: pass
    
    current = "无活跃任务"
    for line in reversed(log_tail):
        if "[标注]" in line:
            current = line.strip()
            break
    
    running = False
    try:
        result = subprocess.run(["pgrep", "-f", "scripts/annotate.py"], capture_output=True)
        running = result.returncode == 0 and bool(result.stdout.strip())
    except: pass
    
    return {
        "total": total,
        "done": done,
        "remain": remain,
        "pct": pct,
        "current": current,
        "running": running,
        "log": log_tail
    }

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=W, **k)
    def do_GET(self):
        if self.path == "/api/annotate_progress":
            b = json.dumps(get_progress(), ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
            return
        if self.path == "/":
            self.path = "/annotate.html"
        return super().do_GET()
    def log_message(self, f, *a): pass

if __name__ == "__main__":
    srv = HTTPServer(("0.0.0.0", 8766), H)
    print("🚀 http://localhost:8766")
    srv.serve_forever()
