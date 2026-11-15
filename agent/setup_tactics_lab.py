"""Install the hash-pinned v1114 runtime locally; optionally start its loopback API.

Runtime assets stay in ignored .rosebot/ and are never redistributed with Rosebot.
No game installation or save is modified. Requires the user's compatible FM27.
"""
import argparse
import hashlib
import io
import os
from pathlib import Path
import struct
import subprocess
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / '.rosebot/tactics-lab'
URL = 'https://github.com/lqf0624/fm-tactics-lab/releases/download/v1114/FM27-Tactics-Lab-v1114.exe'
SHA256 = '0f7762539fa2558bc16627a44d95eeee868e2a3f3aa438b8922b4d6399fbff69'


def install():
    DIRECTORY.mkdir(parents=True, exist_ok=True)
    executable = DIRECTORY / 'FM27-Tactics-Lab-v1114.exe'
    if not executable.exists():
        temporary = executable.with_suffix('.download')
        with urllib.request.urlopen(URL, timeout=60) as response, temporary.open('wb') as output:
            total = 0
            while chunk := response.read(1024*1024):
                total += len(chunk)
                if total > 64*1024*1024:
                    raise ValueError('Release exceeds the expected size limit.')
                output.write(chunk)
        if hashlib.sha256(temporary.read_bytes()).hexdigest() != SHA256:
            raise ValueError('Release checksum mismatch; nothing was executed.')
        temporary.replace(executable)
    raw = executable.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError('Release checksum mismatch; nothing was executed.')
    # Tauri includes the ZIP as a byte array. Validate EOCD fields, rather than
    # mistaking ZIP signatures in executable instructions for the archive.
    cursor, archive = 0, None
    while True:
        end = raw.find(b'PK\x05\x06', cursor)
        if end < 0:
            break
        cursor = end+4
        if end+22 > len(raw):
            continue
        fields = struct.unpack_from('<4s4H2IH', raw, end)
        start = end-fields[5]-fields[6]
        if fields[1:3] != (0, 0) or fields[3] != fields[4] or start < 0 or raw[start:start+4] != b'PK\x03\x04':
            continue
        archive = zipfile.ZipFile(io.BytesIO(raw[start:end+22+fields[7]]))
        break
    if archive is None:
        raise ValueError('Verified runtime archive was not found.')
    runtime = (DIRECTORY / 'runtime').resolve()
    with archive:
        for item in archive.infolist():
            target = (runtime/item.filename).resolve()
            target.relative_to(runtime)
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                payload = archive.read(item)
                # A verified running runtime can be checked again on Windows
                # without trying to overwrite its locked Python DLLs.
                if not target.is_file() or target.read_bytes() != payload:
                    target.write_bytes(payload)
    return runtime


def start(runtime, game_root=None, port=18765):
    import sys
    sys.path.insert(0, str(runtime/'source'))
    # Use the isolated service's documented discovery via stdio only in its own
    # module, so discover Steam here without importing a module that starts a server.
    if not game_root:
        import winreg
        import re
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam') as key:
            steam = Path(winreg.QueryValueEx(key, 'SteamPath')[0])
        libraries = [steam]
        libraries += [Path(v.replace('\\\\', '\\')) for v in re.findall(r'"path"\s+"([^"]+)"',
            (steam/'steamapps/libraryfolders.vdf').read_text(encoding='utf8'))]
        game_root = next((p/'steamapps/common/Football Manager 27' for p in libraries
            if (p/'steamapps/common/Football Manager 27/fm_Data/Plugins/x86_64/game_plugin.dll').is_file()), None)
    if not game_root:
        raise ValueError('Pass --game-root with your compatible FM27 installation.')
    data = DIRECTORY/'data'
    data.mkdir(exist_ok=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith('FM27_')}
    env.update(FM27_ENGINE_ROOT=str(runtime/'engine'), FM27_GAME_ROOT=str(Path(game_root).resolve()),
               FM27_DESKTOP_DATA=str(data), PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    with (DIRECTORY/'service.log').open('ab') as out, (DIRECTORY/'service.err').open('ab') as err:
        process = subprocess.Popen([str(runtime/'python/python.exe'), '-E', '-s', '-B', '-u', '-X', 'utf8',
            str(runtime/'source/desktop_server.py'), '--port', str(port)], env=env, cwd=runtime/'engine',
            stdout=out, stderr=err, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    print(f'Local Tactics Lab service started (PID {process.pid}) at http://127.0.0.1:{port}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start', action='store_true')
    parser.add_argument('--game-root', type=Path)
    parser.add_argument('--port', type=int, default=18765)
    args = parser.parse_args()
    runtime = install()
    print('Verified v1114 runtime ready at ' + str(runtime), flush=True)
    if args.start:
        start(runtime, args.game_root, args.port)
