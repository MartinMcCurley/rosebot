"""Job f3 - why is RoseAI/ invisible to git.

`git status` reports agent/, gsg/ and names/ as untracked but says nothing at
all about RoseAI/, and `git ls-files` tracks only 11 files, none of them in it.
A directory that is neither tracked nor untracked is being ignored, and the rule
doing it has to be found before a .gitignore is written - because a rule in
.git/info/exclude or a global excludesFile would survive one.
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def git(*args):
    r = subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True,
                       text=True, timeout=120, encoding="utf-8", errors="replace")
    return ((r.stdout or "") + (r.stderr or "")).rstrip()


print("=== who is ignoring RoseAI ===")
for path in ("RoseAI", "RoseAI/ui/engine.py", "RoseAI/src/rose_scanner/fm26.py",
             "RoseAI/ui/weights.py", "FMopp.sln", "package-lock.json"):
    out = git("check-ignore", "-v", "--no-index", path)
    print("  %-34s %s" % (path, out or "(not ignored)"))

print("\n=== .git/info/exclude ===")
p = os.path.join(ROOT, ".git", "info", "exclude")
print(open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else "(none)")

print("\n=== global excludes ===")
g = git("config", "--get", "core.excludesFile")
print("  core.excludesFile = %s" % (g or "(unset)"))
if g:
    gp = os.path.expanduser(g)
    print(open(gp, encoding="utf-8", errors="replace").read()
          if os.path.exists(gp) else "  (path does not exist)")

print("\n=== every .gitignore in the tree ===")
for dirpath, dirnames, filenames in os.walk(ROOT):
    if ".git" in os.path.relpath(dirpath, ROOT).split(os.sep):
        continue
    if ".gitignore" in filenames:
        rel = os.path.relpath(os.path.join(dirpath, ".gitignore"), ROOT)
        print("  --- %s ---" % rel)
        print(open(os.path.join(dirpath, ".gitignore"),
                   encoding="utf-8", errors="replace").read())

print("\n=== is RoseAI a submodule or a nested repo ===")
print("  .gitmodules: %s" % ("yes" if os.path.exists(os.path.join(ROOT, ".gitmodules")) else "no"))
print("  RoseAI/.git: %s" % ("yes" if os.path.exists(os.path.join(ROOT, "RoseAI", ".git")) else "no"))
print("  git ls-files -s RoseAI: %r" % git("ls-files", "-s", "RoseAI"))
print("\n=== status including ignored, RoseAI only ===")
print(git("status", "--porcelain", "--ignored", "--", "RoseAI")[:2000])
print("done")
