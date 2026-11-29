"""Open Rosebot in a dedicated Edge app window, reusing a healthy server."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.error
import urllib.request
import career

HERE = Path(__file__).resolve().parent


def identity(url):
    try:
        with urllib.request.urlopen(url + '/api/app', timeout=2) as response:
            identity = json.load(response)
            return identity.get('app') == 'rosebot' and identity.get('career', 'rangers') == career.PROFILE
    except (OSError, ValueError):
        return False


def main():
    port = int(os.environ.get('ROSE_PORT', '8766'))
    url = f'http://127.0.0.1:{port}'
    data = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Rosebot'
    if career.BILLERICAY:
        data = data / career.PROFILE
    data.mkdir(parents=True, exist_ok=True)
    if not identity(url):
        # Do not mistake another application's listening port for Rosebot.
        import socket
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', port)) == 0:
                raise RuntimeError(f'Port {port} is occupied by another app. Set ROSE_PORT to a free port.')
        env = os.environ.copy()
        env['ROSE_NO_BROWSER'] = '1'
        with (data / 'server.log').open('ab') as log:
            process = subprocess.Popen([sys.executable, '-u', str(HERE / 'server.py')],
                cwd=HERE, env=env, stdout=log, stderr=log,
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        for _ in range(100):
            if identity(url):
                break
            if process.poll() is not None:
                # Another simultaneous launch may have won the bind.
                if identity(url):
                    break
                raise RuntimeError(f'Rosebot could not start. See {data / "server.log"}.')
            time.sleep(.2)
        else:
            raise RuntimeError('Rosebot took too long to start. Try opening it again.')
    candidates = [Path(os.environ.get(base, 'C:/Program Files')) / 'Microsoft/Edge/Application/msedge.exe'
                  for base in ('ProgramFiles(x86)', 'ProgramFiles')]
    edge = next((p for p in candidates if p.is_file()), None)
    if edge is None:
        import webbrowser
        webbrowser.open(url)
        return
    subprocess.Popen([str(edge), '--app=' + url,
        '--user-data-dir=' + str(data / 'window'), '--window-size=1440,940', '--no-first-run'],
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, str(error), 'Rosebot could not open', 0x10)
