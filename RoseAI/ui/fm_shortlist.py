"""Read and write FM27 player shortlists in the game's indexed FMF format."""
import ctypes
import io
import os
from pathlib import Path
import struct

MAX_FILE_BYTES = 4 * 1024 * 1024
PLAYER_HEADER = bytes.fromhex('0301666c732e0200018b962d00')
STAFF_HEADER = bytes.fromhex('03016673732e0200018b962d00')
ARCHIVE_HEADER = bytes.fromhex('02016166652e080000')
INDEX_HEADER = bytes.fromhex('0201666d662e080000')


def decode(blob, *, staff=False):
    """Read the UID list in memory, including FM-produced files without frame sizes."""
    import zstandard
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

    def take(reader, size):
        if not 0 <= size <= MAX_FILE_BYTES:
            raise ValueError('Invalid FM shortlist entry size.')
        data = reader.read(size)
        if len(data) != size:
            raise ValueError('Incomplete FM shortlist.')
        return data

    def count(reader, limit):
        value, = struct.unpack('<I', take(reader, 4))
        if value > limit:
            raise ValueError('FM shortlist count exceeds its supported range.')
        return value

    def string(reader):
        return take(reader, count(reader, 1024)).decode('utf-8')

    def unpack(data, limit):
        try:
            if zstandard.get_frame_parameters(data).window_size > MAX_FILE_BYTES:
                raise ValueError('Unsupported FM shortlist compression window.')
            with zstandard.ZstdDecompressor().stream_reader(data) as stream:
                raw = stream.read(limit + 1)
        except zstandard.ZstdError as exc:
            raise ValueError('Invalid compressed FM shortlist data.') from exc
        if len(raw) > limit:
            raise ValueError('FM shortlist entry is too large.')
        return raw

    if not isinstance(blob, bytes) or not 26 <= len(blob) <= MAX_FILE_BYTES or not blob.startswith(ARCHIVE_HEADER):
        raise ValueError('Choose an FM27 .fmf player shortlist.')
    end, start, _ = struct.unpack_from('<QQB', blob, 9)
    if not 17 <= start <= end or blob[9+end:18+end] != INDEX_HEADER:
        raise ValueError('Invalid FM shortlist index.')
    index = io.BytesIO(unpack(blob[end+18:], 256 * 1024))
    name = string(index)
    payloads = {}

    def directory(depth):
        if depth > 4:
            raise ValueError('Invalid shortlist directory structure.')
        for _ in range(count(index, 32)):
            string(index)
            ext = string(index)
            offset, size, raw_size = struct.unpack('<QQQ', take(index, 24))
            take(index, 16)
            if start+offset+size > end:
                raise ValueError('Invalid FM shortlist entry bounds.')
            if ext not in ('.slf', '.ssf', '.aom'):
                continue
            if ext in payloads or size < 40 or raw_size > MAX_FILE_BYTES:
                raise ValueError('Invalid FM shortlist entry.')
            block = blob[9+start+offset:9+start+offset+size]
            if struct.unpack_from('<II', block) != (16, 16):
                raise ValueError('Unsupported FM shortlist encoding.')
            cipher = Cipher(algorithms.AES(block[8:24]), modes.CTR(block[24:40])).decryptor()
            raw = unpack(cipher.update(block[40:]) + cipher.finalize(), raw_size)
            if len(raw) != raw_size:
                raise ValueError('Incomplete FM shortlist entry.')
            payloads[ext] = raw
        for _ in range(count(index, 16)):
            string(index)
            directory(depth+1)

    directory(0)
    extension, header = ('.ssf', STAFF_HEADER) if staff else ('.slf', PLAYER_HEADER)
    metadata_header = bytes.fromhex('03016d6f612e0400') + _string('PLAYER_SHORTLIST_TYPE_HANDLER')
    if index.read(1) or not payloads.get('.aom',b'').startswith(metadata_header) or extension not in payloads:
        raise ValueError('Choose an FM27 staff shortlist.' if staff else 'Choose an FM27 player shortlist.')
    player_data = io.BytesIO(payloads[extension])
    if take(player_data,len(header)) != header:
        raise ValueError('Unsupported FM shortlist version.')
    string(player_data)  # The list's display name can differ from its FMF filename.
    number = count(player_data, 500_000)
    ids = [uid for uid, in struct.iter_unpack('<I',take(player_data,number*4))]
    if player_data.read() != b'\0':
        raise ValueError('Unsupported FM player shortlist layout.')
    return name, ids


def _string(value):
    data = value.encode('utf-8')
    return struct.pack('<I', len(data)) + data


def encode(name, uids, *, staff=False):
    try:
        import zstandard
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError as error:
        raise RuntimeError('FM export requires the RoseAI cryptography and zstandard dependencies.') from error

    # FM27 player shortlist and asset metadata headers, from native player exports.
    slf = ((STAFF_HEADER if staff else PLAYER_HEADER) + _string(name)
           + struct.pack('<I', len(uids)) + struct.pack(f'<{len(uids)}I', *uids) + b'\0')
    details = (bytes.fromhex('03016d6f612e0400') + _string('PLAYER_SHORTLIST_TYPE_HANDLER')
               + _string(name) + bytes(10) + b'\xff' * 16 + _string('Rosebot')
               + bytes.fromhex('0200010002d7208602010010010bc8a6655bd2d12df1'))
    compress = zstandard.ZstdCompressor().compress
    body = bytearray()

    def add_entry(stem, extension, data):
        key, iv = os.urandom(16), os.urandom(16)
        cipher = Cipher(algorithms.AES(key), modes.CTR(iv)).encryptor()
        block = struct.pack('<II', 16, 16) + key + iv + cipher.update(compress(data)) + cipher.finalize()
        offset = len(body)
        body.extend(block)
        return (_string(stem) + _string(extension) + struct.pack('<QQQ', offset, len(block), len(data))
                + bytes.fromhex('00096e88f1ffffff') * 2)

    metadata = add_entry('details', '.aom', details)
    image = add_entry('image', '.img', b'\x01' + bytes(9))
    players = add_entry(name, '.ssf' if staff else '.slf', slf)
    index = (_string(name) + struct.pack('<I', 2) + image + players
             + struct.pack('<I', 1) + _string('_data') + struct.pack('<I', 1) + metadata + bytes(4))
    return (b'\x02\x01afe.\x08\0\0' + struct.pack('<QQB', 17 + len(body), 17, 3) + body
            + b'\x02\x01fmf.\x08\0\0' + compress(index))


def shortlist_directory():
    # Windows' Documents folder can be redirected to another drive or OneDrive.
    documents = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, documents):
        raise OSError('Windows could not locate the Documents folder.')
    return Path(documents.value) / 'Sports Interactive' / 'Football Manager 27' / 'shortlists'


def save(uids, game_date, directory=None, *, staff=False, archive_club=None):
    if not uids:
        raise ValueError('No matches to export.')
    # FM uses 0xffffffff for some records without an assigned database UID.
    valid = [uid for uid in uids if isinstance(uid, int) and 0 < uid < 0xffffffff]
    unique = list(dict.fromkeys(valid))
    if not unique:
        raise ValueError('None of the matching players have an exportable Football Manager UID.')
    directory = directory if directory is not None else shortlist_directory()
    directory.mkdir(parents=True, exist_ok=True)
    kind = 'staff' if staff else 'player' if len(unique)==1 else 'players'
    source = f'{archive_club} archive - ' if archive_club else ''
    stem = f'Rosebot - {source}{game_date} - {len(unique)} {kind}'
    name = stem
    number = 1
    while True:
        path = directory / (name + '.fmf')
        try:
            output = path.open('xb')
        except FileExistsError:
            number += 1
            name = f'{stem} ({number})'
            continue
        try:
            with output:
                output.write(encode(name, unique, staff=staff))
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return {'filename': path.name, 'count': len(unique), 'matches': len(uids),
                'duplicates': len(valid) - len(unique), 'missing': len(uids) - len(valid)}
