"""Job 27 - walk the string table that holds player names.

Record format, deduced from the club-name entries:
    +0  u32 = length + 9
    +4  u32 ?
    +8  u32 ?
    +12 u32 = length
    +16 UTF-8 bytes, NUL-terminated

Rare first names ("Txomin", "Wouter") appear exactly once in memory, so those
hits are the canonical table entries. Walk outwards from them to see what the
table contains and in what order.
"""
import json, os
import memkit as mk

HDR = 16
h = json.load(open(os.path.join(mk.RESULTS, "26_names.json"), encoding="utf-8"))["hits"]
SEEDS = {}
for key, addrs in h.items():
    w, enc = key.split("/")
    if enc == "u8" and len(addrs) <= 60:
        SEEDS[w] = [int(a, 16) for a in addrs]

pid, exe = mk.find_fm()
with mk.Proc(pid) as p:
    def rec_at(a):
        """Read a string record whose text starts at a - HDR."""
        base = a - HDR
        d = p.read(base, HDR)
        if len(d) < HDR:
            return None
        size = int.from_bytes(d[0:4], "little")
        ln = int.from_bytes(d[12:16], "little")
        if not (0 < ln < 200) or size != ln + 9:
            return None
        txt = p.read(a, ln + 1)
        if len(txt) < ln:
            return None
        try:
            return {"addr": base, "len": ln, "text": txt[:ln].decode("utf-8"),
                    "f4": int.from_bytes(d[4:8], "little"),
                    "f8": int.from_bytes(d[8:12], "little")}
        except UnicodeDecodeError:
            return None

    def walk(start, direction, n=14):
        """Step record to record. Each record occupies HDR + len + padding."""
        out = []
        a = start
        for _ in range(n):
            r = rec_at(a)
            if not r:
                break
            if direction > 0:
                nxt = r["addr"] + HDR + r["len"] + 1
                nxt = (nxt + 7) & ~7          # 8-byte aligned
                probe = None
                for pad in (0, 8, 16):
                    probe = rec_at(nxt + pad + HDR)
                    if probe:
                        a = nxt + pad + HDR
                        break
                if not probe:
                    break
                out.append(probe)
            else:
                found = None
                for back in range(HDR + 1, 260):
                    q = rec_at(r["addr"] - back + HDR)
                    if q and q["addr"] + HDR + q["len"] + 1 <= r["addr"] + 8:
                        found = q
                        break
                if not found:
                    break
                a = found["addr"] + HDR
                out.append(found)
        return out

    for w in ("Txomin", "Wouter", "Flavio", "Gary", "Smit", "Mills", "Robinson"):
        for a in SEEDS.get(w, [])[:3]:
            r = rec_at(a)
            if not r:
                continue
            print("\n" + "=" * 68)
            print("%-9s @ 0x%x   len %d  f4=%d f8=%d" % (w, a, r["len"], r["f4"], r["f8"]))
            print("=" * 68)
            back = walk(a, -1, 10)[::-1]
            fwd = walk(a, +1, 10)
            for q in back:
                print("   ... 0x%x  f4=%-8d f8=%-3d  %r" % (q["addr"], q["f4"], q["f8"], q["text"]))
            print("  >>>> 0x%x  f4=%-8d f8=%-3d  %r" % (r["addr"], r["f4"], r["f8"], r["text"]))
            for q in fwd:
                print("   ... 0x%x  f4=%-8d f8=%-3d  %r" % (q["addr"], q["f4"], q["f8"], q["text"]))
            break
