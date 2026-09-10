"""Job 16 - final end-to-end test of the shipped package."""
import subprocess, sys, os
src = r"C:\projects\rosebot\RoseAI\src"
env = dict(os.environ); env["PYTHONPATH"] = src
for args in (["--uid", "2000391880"], []):
    print("=" * 70)
    print("python -m rose_scanner.live %s" % " ".join(args))
    print("=" * 70)
    r = subprocess.run([sys.executable, "-m", "rose_scanner.live"] + args,
                       cwd=src, env=env, capture_output=True, timeout=900)
    print(r.stdout.decode("utf-8", "replace")[:4000])
    if r.stderr.strip():
        print("STDERR:", r.stderr.decode("utf-8", "replace")[:2000])
