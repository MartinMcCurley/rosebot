"""Job 91 - why did Attach do nothing? Test the launcher's own Python."""
import os, subprocess, sys, socket, traceback
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

UI = r"C:\projects\rosebot\RoseAI\ui"
print("agent python:", sys.version.split()[0], sys.executable)

# 1. what does the launcher actually run?
for cmd in (["python", "-V"], ["py", "-3", "-V"]):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30, shell=True)
        print("  %-12s -> rc=%d %s%s" % (" ".join(cmd), r.returncode,
                                         r.stdout.strip(), r.stderr.strip()))
    except Exception as e:
        print("  %-12s -> %s" % (" ".join(cmd), e))

# 2. import the whole app under BOTH pythons and show any traceback
probe = (
    "import sys;sys.path.insert(0,r'%s')\n"
    "import server, manager, tactic, engine, fm26\n"
    "print('IMPORT OK', sys.version.split()[0])\n"
    "print('has scan:', hasattr(engine.Rose, 'scan'))\n"
    "print('tactic vt: 0x%%x' %% tactic.VT_RVA)\n" % UI
)
for cmd in (["python", "-c", probe], ["py", "-3", "-c", probe]):
    label = " ".join(cmd[:2])
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, shell=True,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        print("\n--- import test with %s (rc=%d)" % (label, r.returncode))
        print(r.stdout.strip() or "(no stdout)")
        if r.stderr.strip():
            print("STDERR:\n" + r.stderr.strip()[-3000:])
    except Exception as e:
        print("\n--- import test with %s FAILED: %s" % (label, e))

# 3. is anything already listening on 8765?
s = socket.socket()
s.settimeout(2)
try:
    s.connect(("127.0.0.1", 8765))
    print("\nport 8765: SOMETHING IS LISTENING")
except Exception as e:
    print("\nport 8765: nothing listening (%s)" % e)
finally:
    s.close()

# 4. is FM even running?
sys.path.insert(0, r"C:\projects\rosebot\agent")
import memkit as mk
pid, exe = mk.find_fm()
print("FM running:", bool(pid), pid, exe)
