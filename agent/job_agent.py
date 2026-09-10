"""Folder-watching job runner.

Watches agent/jobs/ for *.py files, runs each one in its own subprocess with
agent/ on sys.path, and writes combined stdout+stderr to agent/results/<name>.out.txt.
Finished job scripts are moved to agent/done/.

This exists so work can be driven by dropping files into the folder rather than
typing into a terminal. Start it once and leave it running.
"""

import os
import shutil
import subprocess
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
JOBS = os.path.join(HERE, "jobs")
RESULTS = os.path.join(HERE, "results")
DONE = os.path.join(HERE, "done")
HEARTBEAT = os.path.join(RESULTS, "_agent_status.txt")

for d in (JOBS, RESULTS, DONE):
    os.makedirs(d, exist_ok=True)


def status(msg):
    line = "%s  %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    try:
        with open(HEARTBEAT, "w", encoding="utf-8") as f:
            f.write("pid=%d\npython=%s\nbits=%d\ncwd=%s\n%s\n"
                    % (os.getpid(), sys.executable, 64 if sys.maxsize > 2**32 else 32,
                       HERE, line))
    except OSError:
        pass


def stable(path, tries=6, delay=0.25):
    """Wait until a file stops growing, so we never run a half-written script."""
    last = -1
    for _ in range(tries):
        try:
            cur = os.path.getsize(path)
        except OSError:
            return False
        if cur == last and cur > 0:
            return True
        last = cur
        time.sleep(delay)
    return last > 0


def run_job(path):
    name = os.path.splitext(os.path.basename(path))[0]
    out_path = os.path.join(RESULTS, name + ".out.txt")
    status("running %s" % os.path.basename(path))
    started = time.time()
    env = dict(os.environ)
    env["PYTHONPATH"] = HERE + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"   # names carry accents; cp1252 cannot print them
    env["ROSE_AGENT_DIR"] = HERE
    try:
        proc = subprocess.run(
            [sys.executable, path],
            cwd=HERE,
            env=env,
            capture_output=True,
            timeout=3600,
        )
        body = proc.stdout.decode("utf-8", "replace")
        err = proc.stderr.decode("utf-8", "replace")
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        body, err, rc = "", "TIMEOUT after 3600s", -9
    except Exception:
        body, err, rc = "", traceback.format_exc(), -1

    elapsed = time.time() - started
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("### job=%s rc=%s elapsed=%.1fs finished=%s\n"
                % (name, rc, elapsed, time.strftime("%Y-%m-%d %H:%M:%S")))
        f.write(body)
        if err.strip():
            f.write("\n### STDERR ###\n")
            f.write(err)
    try:
        dest = os.path.join(DONE, os.path.basename(path))
        if os.path.exists(dest):
            os.remove(dest)
        shutil.move(path, dest)
    except OSError:
        try:
            os.remove(path)
        except OSError:
            pass
    status("finished %s rc=%s in %.1fs -> results/%s.out.txt" % (name, rc, elapsed, name))


def main():
    status("agent started, watching %s" % JOBS)
    idle = 0
    while True:
        try:
            files = sorted(
                f for f in os.listdir(JOBS)
                if f.endswith(".py") and not f.startswith("_")
            )
        except OSError:
            files = []
        if files:
            idle = 0
            for f in files:
                p = os.path.join(JOBS, f)
                if stable(p):
                    run_job(p)
        else:
            idle += 1
            if idle % 30 == 0:
                status("idle, waiting for jobs")
        time.sleep(1.0)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        status("agent stopped by user")
