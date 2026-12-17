"""Run a benchmark command and report wall time, CPU and peak RSS of the child.

Usage: python3 measure.py <label> -- <command> [args...]
Uses wait4/rusage so the measurement covers the whole benchmark process.
"""
import json
import os
import subprocess
import sys
import time

label = sys.argv[1]
assert sys.argv[2] == "--"
command = sys.argv[3:]
start = time.perf_counter()
process = subprocess.Popen(command)
_, status, usage = os.wait4(process.pid, 0)
process.returncode = os.waitstatus_to_exitcode(status)
wall = time.perf_counter() - start
if status != 0:
    sys.exit(f"benchmark failed with status {status}")
print(json.dumps({
    "label": label,
    "wall_s": round(wall, 3),
    "cpu_user_s": round(usage.ru_utime, 3),
    "cpu_sys_s": round(usage.ru_stime, 3),
    "max_rss_kib": usage.ru_maxrss,
}), file=sys.stderr)
