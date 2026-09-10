"""Job f2 - the real repo survey. Reads only, changes nothing.

jobf1 resolved ROOT one level short and surveyed agent/ instead of the repo, so
its size and secret scan covered a fraction of the tree. Redo it properly before
anything is staged, because two things it did find are already disqualifying:

  - the remote points at MartinMcCurley/FMopp, not the new rosebot
  - gsg/ is a Genie Scout install, and Genie Scout keeps a licence file
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))   # jobs -> agent -> repo

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def git(*args):
    r = subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True,
                       text=True, timeout=120, encoding="utf-8", errors="replace")
    return ((r.stdout or "") + (r.stderr or "")).rstrip()


print("root: %s" % ROOT)
print("git toplevel: %s" % git("rev-parse", "--show-toplevel"))
print("\n=== top level of the repo ===")
for e in sorted(os.listdir(ROOT)):
    p = os.path.join(ROOT, e)
    kind = "dir " if os.path.isdir(p) else "file"
    nested = " <-- has its own .git" if os.path.isdir(os.path.join(p, ".git")) else ""
    print("  %s %s%s" % (kind, e, nested))

print("\n=== full status ===")
st = git("status", "--porcelain", "--untracked-files=normal").splitlines()
print("  %d entries" % len(st))
for line in st:
    print("   ", line)

print("\n=== what git already tracks, by top folder ===")
tracked = git("ls-files").splitlines()
by = {}
for f in tracked:
    top = f.split("/")[0] if "/" in f else "(root)"
    by[top] = by.get(top, 0) + 1
print("  %d tracked files" % len(tracked))
for k, v in sorted(by.items(), key=lambda kv: -kv[1]):
    print("     %-28s %d" % (k, v))

print("\n=== size of the whole tree ===")
sizes, big, total = {}, [], 0
for dirpath, dirnames, filenames in os.walk(ROOT):
    parts = os.path.relpath(dirpath, ROOT).split(os.sep)
    if ".git" in parts:
        continue
    top = parts[0] if parts[0] != "." else "(root)"
    for fn in filenames:
        fp = os.path.join(dirpath, fn)
        try:
            n = os.path.getsize(fp)
        except OSError:
            continue
        sizes[top] = sizes.get(top, 0) + n
        total += n
        if n > 5 << 20:
            big.append((n, os.path.relpath(fp, ROOT)))
print("  total %.1f MB" % (total / 1048576))
for k, v in sorted(sizes.items(), key=lambda kv: -kv[1]):
    print("     %-28s %8.1f MB" % (k, v / 1048576))
print("\n  over 5 MB:")
for n, fp in sorted(big, reverse=True)[:25]:
    print("     %8.1f MB  %s" % (n / 1048576, fp))

print("\n=== licence keys, credentials, binaries that should never be pushed ===")
SUSPECT_EXT = (".key", ".pem", ".env", ".g26", ".lic", ".dat", ".exe", ".dll")
hits = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    parts = os.path.relpath(dirpath, ROOT).split(os.sep)
    if ".git" in parts:
        continue
    for fn in filenames:
        if fn.lower().endswith(SUSPECT_EXT):
            fp = os.path.relpath(os.path.join(dirpath, fn), ROOT)
            try:
                n = os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                n = 0
            hits.append((fp, n))
for fp, n in sorted(hits)[:40]:
    print("     %-60s %.1f KB" % (fp, n / 1024))
print("  %d in total" % len(hits))

print("\n=== does an SSH key exist for the git@ remote ===")
ssh = os.path.expanduser("~/.ssh")
print("  %s: %s" % (ssh, ", ".join(sorted(os.listdir(ssh))) if os.path.isdir(ssh) else "no .ssh directory"))
print("\n=== remote and branch ===")
print(git("remote", "-v"))
print("  branch: %s" % git("rev-parse", "--abbrev-ref", "HEAD"))
print("done")
