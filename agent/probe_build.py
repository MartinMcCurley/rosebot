"""Read-only RTTI discovery after a game patch. Does not scan or dump the heap.

Run from any directory: python agent/probe_build.py
Prints the module fingerprint, version strings, class vtable RVAs and subobject
offsets. These identify objects, NOT their field layouts; validate fields before
adding a build to rose_scanner/builds.py.
"""
import json
import argparse
import datetime as dt
from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "RoseAI/src/rose_scanner"))
import builds
import memkit


def image_sections(read, base):
    """Describe PE section ownership; date-shaped instructions are not clocks."""
    header = read(base, 16384)
    builds.fingerprint(read, base)
    pe = struct.unpack_from('<I', header, 60)[0]
    count = struct.unpack_from('<H', header, pe + 6)[0]
    optlen = struct.unpack_from('<H', header, pe + 20)[0]
    sections = []
    for i in range(count):
        off = pe + 24 + optlen + i * 40
        name = header[off:off + 8].rstrip(b'\0').decode('ascii', errors='replace')
        size, rva = struct.unpack_from('<II', header, off + 8)
        flags = struct.unpack_from('<I', header, off + 36)[0]
        sections.append({'name': name, 'rva': rva, 'size': size,
                         'writable': bool(flags & 0x80000000),
                         'executable': bool(flags & 0x20000000)})
    return sections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=dt.date.fromisoformat,
                        help="Date displayed in FM, YYYY-MM-DD; report possible native clock RVAs")
    parser.add_argument("--output", type=Path, help="Write the diagnostic JSON to this file")
    args = parser.parse_args()
    pid, exe = memkit.find_fm()
    with memkit.Proc(pid) as process:
        module = next(m for m in process.modules() if m["name"].lower() == "game_plugin.dll")
        base, size = module["base"], module["size"]
        blobs = [(r["base"], process.read_safe(r["base"], r["size"]))
                 for r in process.regions(types=(memkit.MEM_IMAGE,))
                 if base <= r["base"] < base + size]

        def find(needle, align=1):
            for start, data in blobs:
                index = data.find(needle)
                while index >= 0:
                    if (start + index) % align == 0:
                        yield start + index
                    index = data.find(needle, index + 1)

        classes = {}
        # Include staff, player/coaches, search sessions and finance when
        # rediscovering addresses, even on an as-yet unknown patch.
        names = {name for profile in builds.FINGERPRINT_PROFILES.values()
                 for _, name, _ in profile.rtti_checks()}
        for name in sorted(names):
            tables = []
            for address in find(name + b"\0"):
                descriptor = address - 16 - base
                for hit in find(struct.pack("<I", descriptor), 4):
                    col = hit - 12
                    data = process.read(col, 24)
                    if len(data) != 24:
                        continue
                    sig, offset, _, td, _, self_rva = struct.unpack("<6I", data)
                    if sig != 1 or self_rva != col - base or td != descriptor:
                        continue
                    for holder in find(struct.pack("<Q", col), 8):
                        tables.append({"rva": hex(holder + 8 - base), "offset": offset})
            classes[name.decode()] = tables
        versions = sorted({v.decode() for _, data in blobs
                           for v in re.findall(rb"2[67]\.\d+\.\d+\+\d+", data)})
        report = {"process": exe, "fingerprint": [hex(v) for v in
                  builds.fingerprint(process.read, base)], "versions": versions,
                  "classes": classes}
        sections = image_sections(process.read, base)
        try:
            build = builds.detect_build(process.read, base)
            date = builds.read_game_date(process.read, base, build)
            report["supported_profile"] = build.name
            report["live_date"] = str(date) if date else None
        except builds.UnsupportedBuild as exc:
            report["supported_profile"] = None
            report["reason"] = str(exc)
        if args.date:
            # Time bits 9..15 vary independently of the calendar. A match is a
            # candidate only: never install or enable an offset from this scan.
            day = args.date.timetuple().tm_yday
            suffix = struct.pack("<H", args.date.year)
            candidates = []
            for address in find(suffix):
                at = address - 2
                if at % 4:
                    continue
                raw = process.u32(at)
                if raw is not None and raw & 0x1ff == day:
                    section = next((s for s in sections
                                    if s['rva'] <= at - base < s['rva'] + s['size']), {})
                    candidates.append({"rva": hex(at - base), "raw": hex(raw),
                                       "section": section.get('name'),
                                       "writable": section.get('writable', False),
                                       "executable": section.get('executable', True)})
            report['expected_date'] = str(args.date)
            report["clock_candidates"] = candidates
            report["clock_note"] = "Candidates only. Verify across different game dates before adding to a profile."
        output = json.dumps(report, indent=2)
        # Preserve the diagnostic on stdout even if the requested path is wrong.
        print(output, flush=True)
        if args.output:
            args.output.write_text(output + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
