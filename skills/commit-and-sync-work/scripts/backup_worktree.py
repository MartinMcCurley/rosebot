"""Back up Git-visible files and history without changing the working tree."""
import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile


def git(*args):
    return subprocess.check_output(['git', *args])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--destination', type=Path, help='New directory outside the repository')
    args = parser.parse_args()
    root = Path(git('rev-parse', '--show-toplevel').decode().strip()).resolve()
    stamp = dt.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    target = (args.destination or Path.home() / '.codex/backups' / f'{root.name}-{stamp}').resolve()
    if target == root or root in target.parents:
        parser.error('The backup must be outside the repository.')
    target.mkdir(parents=True, exist_ok=False)
    paths = set(git('-C', str(root), 'ls-files', '--cached', '--others', '--exclude-standard', '-z').decode().split('\0')) - {''}
    manifest, deleted = {}, []
    with zipfile.ZipFile(target / 'working-tree.zip', 'w', zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(paths):
            path = root / name
            if path.is_file():
                content = path.read_bytes()
                manifest[name] = hashlib.sha256(content).hexdigest()
                archive.writestr(name, content)
            else:
                deleted.append(name)
    (target / 'manifest.json').write_text(json.dumps({'repository': str(root), 'files': manifest, 'deleted': deleted}, indent=2), encoding='utf-8')
    (target / 'index.patch').write_bytes(git('-C', str(root), 'diff', '--cached', '--binary'))
    (target / 'status.txt').write_bytes(git('-C', str(root), 'status', '--porcelain=v1'))
    subprocess.run(['git', '-C', str(root), 'bundle', 'create', str(target / 'history.bundle'), '--all'], check=True)
    with zipfile.ZipFile(target / 'working-tree.zip') as archive:
        if archive.testzip() is not None:
            raise RuntimeError('Backup archive validation failed.')
        for name, digest in manifest.items():
            if hashlib.sha256(archive.read(name)).hexdigest() != digest:
                raise RuntimeError(f'Backup content mismatch: {name}')
    print(json.dumps({'backup': str(target), 'files': len(manifest), 'deleted_paths': deleted, 'verified': True}))


if __name__ == '__main__':
    main()
