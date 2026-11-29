"""Write FM27 player shortlists in the game's indexed FMF archive format."""
import ctypes
import os
from pathlib import Path
import struct


def _string(value):
    data = value.encode('utf-8')
    return struct.pack('<I', len(data)) + data


def encode(name, uids):
    try:
        import zstandard
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    except ImportError as error:
        raise RuntimeError('FM export requires the RoseAI cryptography and zstandard dependencies.') from error

    # FM27 player shortlist and asset metadata headers, from native player exports.
    slf = (bytes.fromhex('0301666c732e0200018b962d00') + _string(name)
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
    players = add_entry(name, '.slf', slf)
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


def save(uids, game_date, directory=None):
    if not uids:
        raise ValueError('No players match the applied filters.')
    # FM uses 0xffffffff for some records without an assigned database UID.
    valid = [uid for uid in uids if isinstance(uid, int) and 0 < uid < 0xffffffff]
    unique = list(dict.fromkeys(valid))
    if not unique:
        raise ValueError('None of the matching players have an exportable Football Manager UID.')
    directory = directory if directory is not None else shortlist_directory()
    directory.mkdir(parents=True, exist_ok=True)
    stem = f'Rosebot - {game_date} - {len(unique)} player' + ('s' if len(unique) != 1 else '')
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
                output.write(encode(name, unique))
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return {'filename': path.name, 'count': len(unique), 'matches': len(uids),
                'duplicates': len(valid) - len(unique), 'missing': len(uids) - len(valid)}
