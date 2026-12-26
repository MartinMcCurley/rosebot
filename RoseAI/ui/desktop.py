"""Open Rosebot in a dedicated Edge app window, reusing a healthy server."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback
import urllib.request
import webbrowser

HERE = Path(__file__).resolve().parent


def identity(url, profile):
    try:
        with urllib.request.urlopen(url + '/api/app', timeout=2) as response:
            identity = json.load(response)
            return identity.get('app') == 'rosebot' and identity.get('career', 'rangers') == profile
    except (OSError, ValueError):
        return False


def open_window(url, data):
    candidates = [Path(os.environ.get(base, 'C:/Program Files')) / 'Microsoft/Edge/Application/msedge.exe'
                  for base in ('ProgramFiles(x86)', 'ProgramFiles')]
    edge = next((p for p in candidates if p.is_file()), None)
    if edge is not None:
        try:
            process = subprocess.Popen([str(edge), '--app=' + url,
                '--user-data-dir=' + str(data / 'window'), '--window-size=1440,940', '--no-first-run'])
            # Edge can exit successfully after opening the window in an existing process.
            if process.wait(timeout=2) == 0:
                return
        except subprocess.TimeoutExpired:
            return
        except OSError:
            pass
    if not webbrowser.open(url):
        raise RuntimeError(f'Rosebot is running at {url}, but could not open a browser. Open that address manually.')


def main(data):
    import career

    port = int(os.environ.get('ROSE_PORT', '8766'))
    url = f'http://127.0.0.1:{port}'
    if career.BILLERICAY:
        data = data / career.PROFILE
    data.mkdir(parents=True, exist_ok=True)
    if not identity(url, career.PROFILE):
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
            if identity(url, career.PROFILE):
                break
            if process.poll() is not None:
                # Another simultaneous launch may have won the bind.
                if identity(url, career.PROFILE):
                    break
                raise RuntimeError(f'Rosebot could not start. See {data / "server.log"}.')
            time.sleep(.2)
        else:
            raise RuntimeError('Rosebot took too long to start. Try opening it again.')
    open_window(url, data)


if __name__ == '__main__':
    data = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Rosebot'
    try:
        main(data)
    except Exception as error:
        import ctypes

        message = str(error)
        try:
            data.mkdir(parents=True, exist_ok=True)
            log_path = data / 'launcher.log'
            with log_path.open('a', encoding='utf-8') as log:
                traceback.print_exc(file=log)
            message += f'\n\nLauncher log: {log_path}'
        except OSError:
            pass
        ctypes.windll.user32.MessageBoxW(None, message, 'Rosebot could not open', 0x10)
        sys.exit(1)
