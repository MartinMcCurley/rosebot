"""Job 92 - talk to the server Martin actually has running on 8765."""
import json, sys, time, urllib.request, urllib.error
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
B = "http://127.0.0.1:8765"

def call(path, method="GET", timeout=600):
    t0 = time.time()
    req = urllib.request.Request(B + path, method=method)
    try:
        raw = urllib.request.urlopen(req, timeout=timeout).read()
        dt = time.time() - t0
        try:
            return dt, json.loads(raw)
        except Exception:
            return dt, {"_bytes": len(raw), "_head": raw[:200].decode("utf-8", "replace")}
    except urllib.error.HTTPError as e:
        return time.time() - t0, {"_http": e.code, "_body": e.read()[:2000].decode("utf-8", "replace")}
    except Exception as e:
        return time.time() - t0, {"_error": repr(e)}

dt, d = call("/")
print("GET  /            %.1fs  %s" % (dt, {k: v for k, v in d.items() if k != "_head"}))
dt, d = call("/api/status")
print("GET  /api/status  %.1fs  %s" % (dt, json.dumps(d)[:400]))
dt, d = call("/api/attach", "POST")
print("POST /api/attach  %.1fs  %s" % (dt, json.dumps(d)[:800]))
dt, d = call("/api/status")
print("GET  /api/status  %.1fs  %s" % (dt, json.dumps(d)[:400]))
dt, d = call("/api/managers")
print("GET  /api/managers %.1fs %s" % (dt, json.dumps(d)[:400]))
if isinstance(d, dict) and d.get("rose"):
    dt, m = call("/api/manager?team=" + d["rose"]["team"])
    print("GET  /api/manager  %.1fs  %s" % (dt, json.dumps(m)[:300]))
