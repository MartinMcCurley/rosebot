"""Job f1 - what state is version control actually in.

device_bash cannot mount the connected folders, so this job runner is the only
shell available on the machine. Report before changing anything: is there a
remote, is there history, are credentials configured, and - the one that
actually bites - is there anything in here too big or too private to push.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def git(*args, cwd=ROOT):
    try:
        r = subprocess.run(["git"] + list(args), cwd=cwd, capture_output=True,
                           text=True, timeout=60, encoding="utf-8", errors="replace")
        return (r.stdout or "") + (r.stderr or "")
    except FileNotFoundError:
        return "<git not installed>"
    except Exception as exc:
        return "<%s>" % exc


print("repo root: %s" % ROOT)
print("\n=== git available ===")
print(git("--version").strip())

print("\n=== identity ===")
for k in ("user.name", "user.email", "credential.helper", "init.defaultBranch"):
    print("  %-22s %s" % (k, git("config", "--get", k).strip() or "(unset)"))

print("\n=== gh cli ===")
try:
    r = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True,
                       timeout=60, encoding="utf-8", errors="replace")
    print((r.stdout or "") + (r.stderr or ""))
except FileNotFoundError:
    print("  gh not installed")
except Exception as exc:
    print("  %s" % exc)

print("\n=== remotes ===")
print(git("remote", "-v").strip() or "  (none)")

print("\n=== branch and history ===")
print("  branch: %s" % git("rev-parse", "--abbrev-ref", "HEAD").strip())
print("  commits: %s" % git("rev-list", "--count", "HEAD").strip())
print(git("log", "--oneline", "-8"))

print("\n=== .gitignore ===")
gi = os.path.join(ROOT, ".gitignore")
if os.path.exists(gi):
    print(open(gi, encoding="utf-8", errors="replace").read())
else:
    print("  NONE — everything below would be committed as-is")

print("\n=== status (first 40) ===")
st = git("status", "--porcelain").splitlines()
print("  %d changed/untracked entries" % len(st))
for line in st[:40]:
    print("   ", line)
if len(st) > 40:
    print("    ... and %d more" % (len(st) - 40))

print("\n=== what is actually in here, by size ===")
sizes = {}
big = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    if ".git" in dirpath.split(os.sep):
        continue
    rel = os.path.relpath(dirpath, ROOT)
    top = rel.split(os.sep)[0] if rel != "." else "(root)"
    for fn in filenames:
        fp = os.path.join(dirpath, fn)
        try:
            n = os.path.getsize(fp)
        except OSError:
            continue
        sizes[top] = sizes.get(top, 0) + n
        if n > 5 << 20:
            big.append((n, os.path.relpath(fp, ROOT)))
for top, n in sorted(sizes.items(), key=lambda kv: -kv[1]):
    print("  %-24s %8.1f MB" % (top, n / 1048576))
print("\n  files over 5 MB — GitHub warns at 50 and refuses at 100:")
for n, fp in sorted(big, reverse=True)[:20]:
    print("     %8.1f MB  %s" % (n / 1048576, fp))
if not big:
    print("     none")

print("\n=== anything that looks like a secret or a licence key ===")
for dirpath, dirnames, filenames in os.walk(ROOT):
    if ".git" in dirpath.split(os.sep):
        continue
    for fn in filenames:
        low = fn.lower()
        if (low.endswith((".key", ".pem", ".env"))
                or low in ("key.g26", "credentials", "secrets.json")):
            print("   ", os.path.relpath(os.path.join(dirpath, fn), ROOT))
print("done")
