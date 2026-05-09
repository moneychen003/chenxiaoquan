#!/usr/bin/env python3
import subprocess
import os

from common import setup_env
setup_env()

env = os.environ.copy()
env["PATH"] = "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"

# 启动 monitor_gen
p1 = subprocess.Popen(
    ["python3", "monitor_gen.py"],
    cwd="~/projects/chenxiaoquan",
    stdout=open("~/projects/chenxiaoquan/logs/monitor_gen.out", "w"),
    stderr=subprocess.STDOUT,
    close_fds=True,
    start_new_session=True,
    env=env,
)
with open("~/projects/chenxiaoquan/logs/monitor_gen.pid", "w") as f:
    f.write(str(p1.pid))

# 启动 http.server
p2 = subprocess.Popen(
    ["python3", "-m", "http.server", "8765"],
    cwd="~/projects/chenxiaoquan",
    stdout=open("~/projects/chenxiaoquan/logs/http_server.out", "w"),
    stderr=subprocess.STDOUT,
    close_fds=True,
    start_new_session=True,
    env=env,
)
with open("~/projects/chenxiaoquan/logs/http_server.pid", "w") as f:
    f.write(str(p2.pid))

print(f"monitor_gen PID: {p1.pid}")
print(f"http_server PID: {p2.pid}")
