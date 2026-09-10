"""What is actually running on 8765 right now, and does attach work?"""
import json, socket, sys, time, urllib.request, urllib.error
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
B = "http://127.0.0.1:8765"

s = socket.socket(); s.settimeout(2)
try:
    s.connect(("127.0.0.1", 8765)); print("port 8765: listening")
except Exception as e:
    print("port 8765: NOTHING LISTENING (%s)  <- the Rose-bot window is not running" % e)
    raise SystemExit
finally:
    s.close()

def get(path, method="GET", timeout=300):
    t0 = time.time()
    try:
        raw = urllib.request.urlopen(urllib.request.Request(B + path, method=method), timeout=timeout).read()
        return time.time() - t0, raw
    except urllib.error.HTTPError as e:
        return time.time() - t0, b"HTTP %d: " % e.code + e.read()[:1500]
    except Exception as e:
        return time.time() - t0, ("ERROR " + repr(e)).encode()

dt, page = get("/")
print("\nGET /  %.1fs  %d bytes" % (dt, len(page)))
print("  page is the NEW one:", b"Reading the squad and the tactic" in page)
print("  page has progress attach:", b"Looking for Football Manager" in page or b"phase_pct" in page)

dt, raw = get("/api/status")
try:
    st = json.loads(raw)
    print("\nGET /api/status  %.1fs" % dt)
    print("  server code is NEW:", "phase" in st)
    print("  attached=%s players=%s pid=%s error=%s" % (st.get("attached"), st.get("players"), st.get("pid"), st.get("error")))
    print("  phase=%r pct=%s busy=%s" % (st.get("phase"), st.get("phase_pct"), st.get("busy")))
except Exception as e:
    print("status not json:", raw[:300])

print("\nPOST /api/attach ...")
dt, raw = get("/api/attach", "POST", timeout=300)
print("  %.1fs  %s" % (dt, raw[:600].decode("utf-8", "replace")))

# is FM even running?
sys.path.insert(0, r"C:\projects\rosebot\agent")
import memkit as mk
pid, exe = mk.find_fm()
print("\nFM running:", bool(pid), pid, exe)
