"""Read UID-named local FM artwork. The HTTP API never accepts a filesystem path."""
from functools import lru_cache
import os
from pathlib import Path
import re
import stat
import struct
import threading
import zlib

import fm_shortlist


ART_ROUTE = re.compile(r'/api/art/(player|club)/([1-9][0-9]{0,9})\Z')
CLUB_FILE = re.compile(r'([1-9][0-9]{0,9})(?:_club)?\.png\Z', re.I)
PNG = b'\x89PNG\r\n\x1a\n'
IEND = b'\0\0\0\0IEND\xaeB\x60\x82'
MAX_BYTES = 4 * 1024**2


def valid_uid(uid):
    return type(uid) is int and 0 < uid < 0xffffffff


def _png(root, file):
    try:
        # The configured pack itself may be a junction. Files and subfolders
        # inside it cannot redirect the server outside that selected pack.
        resolved = file.resolve(strict=True)
        if not resolved.is_relative_to(root):
            return None
        with resolved.open('rb') as image:
            info = os.fstat(image.fileno())
            if not stat.S_ISREG(info.st_mode) or not 45 <= info.st_size <= MAX_BYTES:
                return None
            header = image.read(24)
            if header[:16] != PNG + b'\0\0\0\rIHDR':
                return None
            if any(not 1 <= n <= 2048 for n in struct.unpack('>II', header[16:24])):
                return None
            contents = header + image.read(info.st_size - len(header))
            if len(contents) != info.st_size or not contents.endswith(IEND):
                return None
            # Verify the complete PNG container before sending user-installed files.
            data = memoryview(contents)
            cursor, has_pixels = len(PNG), False
            while cursor + 12 <= len(data):
                length = int.from_bytes(data[cursor:cursor+4],'big')
                end = cursor + 8 + length
                if end + 4 > len(data):
                    return None
                if zlib.crc32(data[cursor+4:end]) != int.from_bytes(data[end:end+4],'big'):
                    return None
                chunk = data[cursor+4:cursor+8]
                has_pixels |= chunk == b'IDAT' and length > 0
                cursor = end + 4
                if chunk == b'IEND':
                    return contents if cursor == len(data) and has_pixels else None
            return None
    except (OSError, RuntimeError):
        return None


class Graphics:
    def __init__(self, root, genie=None):
        self.faces = [root/name for name in ('faces','iconfaces')]
        self.clubs = [(root/'Logos TCM26',False), (root/'logos'/'clubs',True)]
        if genie is not None:
            self.clubs.append((genie,True))
        self._logos = None
        self.lock = threading.Lock()

    def _crest_index(self):
        with self.lock:
            if self._logos is not None:
                return self._logos
            logos = {}
            # TCM can have country/Clubs/normal subtrees. Visit each entry at
            # most once per process. A similarly numbered competition is excluded.
            for folder, typed in self.clubs:
                if not folder.is_dir():
                    continue
                root = folder.resolve()
                remaining = 180000
                pending = [(root,typed,0)]
                while pending and remaining:
                    directory, is_club, depth = pending.pop()
                    try:
                        with os.scandir(directory) as entries:
                            for entry in entries:
                                remaining -= 1
                                if remaining == 0:
                                    break
                                name = entry.name.lower()
                                if entry.is_dir(follow_symlinks=False):
                                    if depth>=6 or name in {'small','alt','alternative','competitions','nations','confederations'}:
                                        continue
                                    if getattr(entry.stat(follow_symlinks=False),'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                                        continue
                                    pending.append((Path(entry.path),is_club or name in {'clubs','club'},depth+1))
                                elif is_club and (match := CLUB_FILE.fullmatch(name)):
                                    uid = int(match[1])
                                    if valid_uid(uid):
                                        logos.setdefault(uid,(root,Path(entry.path)))
                    except OSError:
                        continue
            self._logos = logos
            return logos

    def club_ids(self, rows):
        logos = self._crest_index()
        return [row['uid'] for row in rows if row['uid'] in logos]

    def _portraits(self, uid):
        for folder in self.faces:
            for name in (f'{uid}.png',f'{uid}_face.png'):
                file = folder / name
                if file.is_file():
                    yield folder.resolve(), file

    def portrait_uid(self, reader, uid):
        if not valid_uid(uid) or not any(self._portraits(uid)):
            return None
        # Several records can share a database ID even when their stable keys differ.
        return uid if sum(p.uid == uid for p in reader.players) == 1 else None

    def image(self, kind, uid):
        if not valid_uid(uid):
            return None
        if kind == 'club':
            match = self._crest_index().get(uid)
            return _png(*match) if match else None
        if kind == 'player':
            for root,file in self._portraits(uid):
                if contents := _png(root,file):
                    return contents
        return None


@lru_cache(maxsize=1)
def installed():
    try:
        home = fm_shortlist.shortlist_directory().parent
    except (OSError, AttributeError):
        home = Path.home()/'Documents'/'Sports Interactive'/'Football Manager 27'
    genie = Path(__file__).resolve().parents[2]/'gsg'/'Pictures'/'Clubs'
    return Graphics(home/'graphics',genie)
