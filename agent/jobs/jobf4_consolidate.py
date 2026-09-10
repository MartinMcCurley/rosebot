"""Job f4 - consolidate everything into one repo, and push it to rosebot.

Four problems, in the order they have to be solved:

  1. RoseAI is recorded as mode 160000 - a submodule gitlink - with no
     .gitmodules and no RoseAI/.git. It was a nested repo once, was added as a
     pointer, and then its .git was removed, so git has been skipping the entire
     application. Eight months of work sits at 11 tracked files because of it.
     Dropping the gitlink turns its contents back into ordinary files.

  2. Paths inside the docs say C:\\projects\\rose-bot. The folder is about to
     become rosebot, so rewrite the path literals - and only the path literals.
     Rose-bot and Rose Bot are the thing's NAME and must not be touched.

  3. origin points at MartinMcCurley/FMopp. Keep it, under the name fmopp, and
     point origin at rosebot. Pushing this history there is what consolidates
     the two: rosebot ends up with everything, including FMopp's two commits.

  4. gsg/ is a Genie Scout install with a licence key in it, and agent/results/
     holds 74 MB of regenerable dumps. .gitignore covers both, and this job
     refuses to commit if either turns up staged anyway.

Guarded: it aborts before committing if RoseAI did not come back, or if
anything from gsg is staged. Nothing is force-pushed.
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

NEW_REMOTE = "https://github.com/MartinMcCurley/rosebot.git"


def git(*args, timeout=300):
    r = subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True,
                       text=True, timeout=timeout, encoding="utf-8", errors="replace")
    out = ((r.stdout or "") + (r.stderr or "")).rstrip()
    return r.returncode, out


def show(label, *args, **kw):
    rc, out = git(*args, **kw)
    print("  $ git %s   -> rc=%d" % (" ".join(args), rc))
    for line in (out.splitlines() if out else []):
        print("      %s" % line)
    return rc, out


print("repo: %s\n" % ROOT)

# ------------------------------------------------------------ 1. the gitlink
print("=== 1. drop the broken RoseAI gitlink ===")
rc, out = git("ls-files", "-s", "RoseAI")
print("  before: %s" % (out or "(nothing)"))
if out.startswith("160000"):
    show("", "rm", "--cached", "RoseAI")
else:
    print("  not a gitlink any more, nothing to do")

# ------------------------------------------------------- 2. rewrite the paths
print("\n=== 2. rewrite path literals for the rename ===")
# Only these exact strings. "Rose-bot" and "Rose Bot" are the product name and
# are deliberately not in this list.
SWAPS = [
    ("C:\\projects\\rose-bot", "C:\\projects\\rosebot"),
    ("C:/projects/rosebot", "C:/projects/rosebot"),
    ("rose-bot\\names", "rosebot\\names"),
    ("rose-bot\\agent", "rosebot\\agent"),
    ("rosebot/agent", "rosebot/agent"),
    ("rosebot/RoseAI", "rosebot/RoseAI"),
]
changed = []
for dirpath, dirnames, filenames in os.walk(ROOT):
    parts = os.path.relpath(dirpath, ROOT).split(os.sep)
    if ".git" in parts or "gsg" in parts or "results" in parts or "__pycache__" in parts:
        continue
    for fn in filenames:
        if not fn.lower().endswith((".md", ".py", ".bat", ".html", ".txt", ".json")):
            continue
        fp = os.path.join(dirpath, fn)
        try:
            text = open(fp, encoding="utf-8", errors="strict").read()
        except (UnicodeDecodeError, OSError):
            continue
        new = text
        for a, b in SWAPS:
            new = new.replace(a, b)
        if new != text:
            open(fp, "w", encoding="utf-8").write(new)
            changed.append(os.path.relpath(fp, ROOT))
print("  %d files rewritten" % len(changed))
for c in changed:
    print("     %s" % c)

# ---------------------------------------------------------------- 3. remotes
print("\n=== 3. remotes ===")
rc, out = git("remote")
names = out.split()
print("  before: %s" % (names or "(none)"))
if "origin" in names:
    rc, cur = git("remote", "get-url", "origin")
    if "rosebot" not in cur:
        if "fmopp" not in names:
            show("", "remote", "rename", "origin", "fmopp")
        else:
            show("", "remote", "remove", "origin")
rc, out = git("remote")
if "origin" not in out.split():
    show("", "remote", "add", "origin", NEW_REMOTE)
else:
    show("", "remote", "set-url", "origin", NEW_REMOTE)
show("", "remote", "-v")
show("", "branch", "-M", "main")

# ------------------------------------------------------------------ 4. stage
print("\n=== 4. stage everything the .gitignore allows ===")
show("", "add", "-A")

rc, staged = git("diff", "--cached", "--name-only")
files = [f for f in staged.splitlines() if f.strip()]
print("  %d files staged" % len(files))
by = {}
for f in files:
    top = f.split("/")[0] if "/" in f else "(root)"
    by[top] = by.get(top, 0) + 1
for k, v in sorted(by.items(), key=lambda kv: -kv[1]):
    print("     %-28s %d" % (k, v))

total = 0
big = []
for f in files:
    fp = os.path.join(ROOT, f.replace("/", os.sep))
    try:
        n = os.path.getsize(fp)
    except OSError:
        continue
    total += n
    if n > 2 << 20:
        big.append((n, f))
print("  total staged: %.1f MB" % (total / 1048576))
for n, f in sorted(big, reverse=True)[:10]:
    print("     %6.1f MB  %s" % (n / 1048576, f))

# ----------------------------------------------------------------- the guards
print("\n=== guards ===")
roseai = [f for f in files if f.startswith("RoseAI/")]
gsg = [f for f in files if f.startswith("gsg/")]
huge = [f for n, f in big if n > 50 << 20]
print("  RoseAI files staged: %d" % len(roseai))
print("  gsg files staged:    %d" % len(gsg))
print("  files over 50 MB:    %d" % len(huge))
if len(roseai) < 10:
    raise SystemExit("ABORT: RoseAI still is not staged - the gitlink fix did not work")
if gsg:
    raise SystemExit("ABORT: Genie Scout files are staged: %s" % gsg[:5])
if huge:
    raise SystemExit("ABORT: file over 50 MB staged: %s" % huge)
print("  all clear")

# ----------------------------------------------------------------- 5. commit
print("\n=== 5. commit ===")
MSG = """Consolidate the project into one repo and rate for the match engine

Restore RoseAI to version control. It was recorded as a submodule gitlink
(mode 160000) with no .gitmodules and no nested .git, so git had been skipping
the whole application and the repo tracked 11 files.

Rate players on what the FM26 match engine rewards rather than on current
ability: weights generated from FM-Arena testing, ranking on a CA-independent
meta score with ability as a tiebreak only.

Read all 13 hidden attributes. The eight person attributes sit at record +760,
found by a census of every byte column; Pressure and Professionalism among them.

Read the club's real transfer and wage budget from db::CLUB_FINANCE, confirmed
against the Recruitment Budgets screen, and gate every target on fee, wage,
reputation, ambition and loyalty before the rating is consulted.

Derive the shape from the tactic in memory instead of a hardcoded constant, and
carry a third name in every position: the young player who is the future there.

Add resale to recruitment so an older signing is priced as the wasting asset it
is, and add Rose.refresh() - a re-read of the same records without sweeping the
heap, eleven times faster than a full attach.

Exclude the Genie Scout install (349 MB and a licence key) and the regenerable
memory dumps, keeping the job logs and the RTTI table.

Co-Authored-By: Claude Opus 5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_019KcEJLwxtE8vy33cPtiJpZ
"""
rc, out = git("commit", "-m", MSG)
print("  rc=%d" % rc)
for line in out.splitlines()[:20]:
    print("     %s" % line)

show("", "log", "--oneline", "-5")

# ------------------------------------------------------------------- 6. push
print("\n=== 6. push ===")
rc, out = show("", "push", "-u", "origin", "main", timeout=600)
if rc != 0:
    print("\n  push failed. Remote is HTTPS and gh is authenticated over HTTPS with")
    print("  the credential manager, so this is usually the repo not being empty.")
    print("  Nothing was force-pushed and the commit is safe locally.")
else:
    print("\n  pushed to %s" % NEW_REMOTE)

show("", "status", "--short")
print("\ndone")
