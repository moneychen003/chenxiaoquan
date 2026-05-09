#!/usr/bin/env python3
import subprocess
import os

os.chdir('~/projects/chenxiaoquan')
os.makedirs('logs', exist_ok=True)

workers = []
for i in range(3):
    log = open(f'logs/worker_{i}.log', 'w')
    p = subprocess.Popen(
        ['python', 'scripts/transcribe_parallel.py', str(i), '3'],
        stdout=log,
        stderr=subprocess.STDOUT
    )
    workers.append(p)
    print(f'Worker {i+1}/3 启动 (PID: {p.pid})')

print(f'\n✅ 已启动 {len(workers)} 个 worker 进程')
print('查看日志：tail -f logs/worker_*.log')
