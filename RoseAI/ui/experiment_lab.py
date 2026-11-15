"""Durable experiment service and loopback-only FM Tactics Lab adapter."""
from copy import deepcopy
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

import experiment_inputs as inputs
import experiment_results as results

ROOT = Path(__file__).resolve().parents[2]
MAX_BYTES = 32 * 1024 * 1024


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError('Simulator redirects are not allowed; use its direct loopback address.')


class Connector:
    def __init__(self, url='http://127.0.0.1:18765'):
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1')
                or parsed.username or parsed.password or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
            raise ValueError('Use a local simulator URL, for example http://127.0.0.1:18765.')
        if parsed.port is None or not 1024 <= parsed.port <= 65535:
            raise ValueError('Specify a local port from 1024 to 65535.')
        self.url = url.rstrip('/')
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, path, data=None):
        if not path.startswith('/api/') or '\\' in path or '..' in path:
            raise ValueError('Invalid simulator API path.')
        request = urllib.request.Request(self.url + path,
            data=inputs.canonical(data).encode('utf-8') if data is not None else None,
            headers={'Content-Type': 'application/json'})
        try:
            with self.opener.open(request, timeout=75) as response:
                raw = response.read(MAX_BYTES+1)
        except urllib.error.HTTPError as error:
            raw = error.read(65536)
            try:
                detail = json.loads(raw).get('error', str(error))
            except (ValueError, AttributeError):
                detail = str(error)
            raise ValueError('Simulator: ' + str(detail)) from error
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise ValueError('Cannot reach Tactics Lab. Start the local service or check its URL. ' + str(error)) from error
        if len(raw) > MAX_BYTES:
            raise ValueError('Simulator response exceeds 32 MB.')
        try:
            return json.loads(raw)
        except ValueError as error:
            raise ValueError('Simulator did not return valid JSON.') from error

    def status(self):
        value = self.request('/api/status')
        if value.get('engine') != 'original_native' or value.get('application_version') != 'v1114':
            raise ValueError('This connector is validated for FM Tactics Lab v1114. Check the service and adapter version.')
        return value

    def ready(self):
        status = self.status()
        compat = status['engine_compatibility']
        if not compat.get('can_simulate') or compat.get('disposition') != 'verified':
            raise ValueError('The native engine is not verified: ' + str(compat.get('reason', 'unknown')))
        return status


class Store:
    def __init__(self, path=None):
        self.path = Path(path or os.environ.get('ROSE_EXPERIMENT_DB') or ROOT / '.rosebot/experiments.sqlite3')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS documents (kind TEXT, id TEXT, scope TEXT, updated REAL, data TEXT, PRIMARY KEY(kind,id))')

    def connect(self):
        return sqlite3.connect(self.path, timeout=30)

    def put(self, kind, document):
        with closing(self.connect()) as db, db:
            db.execute('INSERT OR REPLACE INTO documents VALUES (?,?,?,?,?)',
                (kind, document['id'], document.get('scope', ''), time.time(), inputs.canonical(document)))

    def get(self, kind, key):
        if not isinstance(key, str) or not re.fullmatch('[a-f0-9]{24}', key):
            raise ValueError('Invalid experiment or scenario ID.')
        with closing(self.connect()) as db:
            row = db.execute('SELECT data FROM documents WHERE kind=? AND id=?', (kind, key)).fetchone()
        if row is None:
            raise ValueError('Experiment or scenario was not found.')
        return json.loads(row[0])

    def list(self, kind, scope):
        with closing(self.connect()) as db:
            rows = db.execute('SELECT data FROM documents WHERE kind=? AND scope=? ORDER BY updated DESC LIMIT 100', (kind, scope)).fetchall()
        return [json.loads(r[0]) for r in rows]


class Lab:
    def __init__(self, store=None, connector_factory=Connector):
        self.store = store or Store()
        self.connector_factory = connector_factory
        self.lock = threading.RLock()
        self.thread = None
        self.setup_process = None
        self.active = None
        self.cancel_event = threading.Event()
        self.report_cache = {}
        self.settings_path = ROOT / '.rosebot/experiment-settings.json'
        try:
            self.url = json.loads(self.settings_path.read_text(encoding='utf8'))['url']
        except (OSError, ValueError, KeyError):
            self.url = 'http://127.0.0.1:18765'

    def connector(self):
        return self.connector_factory(self.url)

    def settings(self, data):
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise ValueError('Pause the running experiment before changing the connector.')
            connector = self.connector_factory(data['url'])
            connector.status()
            self.url = connector.url
            temporary = self.settings_path.with_suffix('.tmp')
            temporary.write_text(inputs.canonical({'url': self.url}), encoding='utf8')
            temporary.replace(self.settings_path)
        return self.status()

    def status(self):
        try:
            native = self.connector().status()
            return {'connected': True, 'url': self.url, 'active': self.active,
                    'ready': native['engine_compatibility'].get('disposition') == 'verified'
                             and native['engine_compatibility'].get('can_simulate', False), 'native': native}
        except ValueError as error:
            return {'connected': False, 'ready': False, 'url': self.url, 'active': self.active, 'error': str(error)}

    def setup(self):
        if self.status()['connected']:
            return self.status()
        with self.lock:
            script = ROOT / 'agent/setup_tactics_lab.py'
            log = ROOT / '.rosebot/tactics-lab-setup.log'
            if self.setup_process is None or self.setup_process.poll() is not None:
                with log.open('ab') as output:
                    self.setup_process = subprocess.Popen([sys.executable, str(script), '--start'], cwd=ROOT,
                        stdout=output, stderr=subprocess.STDOUT,
                        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        return {'starting': True, 'message': 'Setting up the verified local simulator. Check connection shortly.', 'log': str(log)}

    def import_scenario(self, data):
        connector = self.connector()
        source = {'name': inputs.label(data.get('filename', 'scenario.json')), 'captured': time.time()}
        if data.get('file_base64'):
            connector.ready()
            base = self.store.get('scenario', data['base_id'])['scenario'] if data.get('base_id') else connector.request('/api/defaults')
            imported = connector.request('/api/import-fmf', {'side': data.get('side', 0), 'scenario': base,
                                                           'file_base64': data['file_base64']})
            scenario = inputs.scenario3(imported['scenario'])
            source.update(native_import=imported['report'], kind='native FMF import',
                notice='FMF imports formations, roles, instructions and mentality. Players, set pieces and taker lists come from the base scenario; verify them separately.')
        else:
            raw = data['scenario']
            scenario = inputs.scenario3(raw)
            source.update(kind='full scenario JSON', file_hash=inputs.digest(raw))
        if data.get('base_id') and data.get('as_opponent'):
            base = self.store.get('scenario', data['base_id'])['scenario']
            scenario['teams'][0] = deepcopy(base['teams'][0])
            source['tested_team_source'] = data['base_id']
        native_status = connector.ready()
        catalog = connector.request('/api/catalog')
        inputs.check_catalog(catalog)
        normalized = inputs.scenario3(connector.request('/api/validate', scenario)['scenario'])
        source['engine'] = native_status['engine_compatibility']
        source['normalization_changed_input'] = inputs.digest(normalized) != inputs.digest(scenario)
        record = {'id': uuid.uuid4().hex[:24], 'scope': inputs.label(data.get('scope', 'Default career'), 250),
            'name': inputs.label(data.get('name', source['name'])), 'scenario': normalized,
            'catalog': catalog, 'hash': inputs.digest(normalized), 'source': source, 'verified': False}
        self.store.put('scenario', record)
        return record

    def verify(self, data):
        record = self.store.get('scenario', data['id'])
        if data.get('hash') != record['hash']:
            raise ValueError('The scenario changed. Review the current preview first.')
        record.update(verified=True, verified_at=time.time())
        self.store.put('scenario', record)
        return record

    def create(self, data, replacements=None):
        connector = self.connector()
        status = connector.ready()
        catalog = connector.request('/api/catalog')
        inputs.check_catalog(catalog)
        ids = data.get('fixtures', [])
        if not isinstance(ids, list) or len(ids) != len(set(ids)):
            raise ValueError('Choose distinct fixtures.')
        fixtures = [self.store.get('scenario', key) for key in ids]
        if any(f['scope'] != data.get('scope') for f in fixtures):
            raise ValueError('All fixtures must belong to the selected career workspace.')
        for f in fixtures:
            old = f['source']['engine']
            now = status['engine_compatibility']
            if any(old.get(k) != now.get(k) for k in ('actual_dll_sha256', 'resource_fingerprint')):
                raise ValueError('The engine changed since import. Re-import and review the fixtures.')
        plan = inputs.build_plan(fixtures, data, connector.request('/api/defaults'), replacements)
        normalized = {}
        for task in plan['tasks']:
            key = task['scenario_hash']
            if key not in normalized:
                result = inputs.scenario3(connector.request('/api/validate', task['scenario'])['scenario'])
                # Any native normalisation is now frozen before the user reviews and starts.
                normalized[key] = result
            task['scenario'] = normalized[key]
            task['scenario_hash'] = inputs.digest(task['scenario'])
            task['id'] = inputs.digest({k: v for k, v in task.items() if k not in ('scenario', 'id')})[:24]
        plan.pop('hash')
        plan['engine'] = {k: status['engine_compatibility'].get(k) for k in
                          ('actual_dll_sha256', 'resource_fingerprint', 'adapter_version')}
        plan['hash'] = inputs.digest(plan)
        record = {'id': uuid.uuid4().hex[:24], 'scope': plan['scope'], 'created': time.time(),
                  'plan': plan, 'status': 'planned', 'receipts': {}, 'jobs': {}, 'identity': None,
                  'connector_url': self.url, 'error': None}
        self.store.put('experiment', record)
        return self.summary(record)

    def summary(self, record):
        plan = record['plan']
        return {k: record[k] for k in ('id', 'scope', 'created', 'status', 'error')} | {
            'name': plan['name'], 'kind': plan['kind'], 'hash': plan['hash'], 'policy': plan['policy'],
            'engine': plan['engine'], 'variants': plan['variants'], 'contexts': plan['contexts'],
            'stages': {k: {'count': len(v), 'first': v[0], 'last': v[-1]} for k, v in plan['stages'].items()},
            'total_matches': plan['total_matches'], 'completed_tasks': len(record['receipts']),
            'total_tasks': len(plan['tasks']), 'valid_matches': sum(len(r['runs']) for r in record['receipts'].values()),
            'active_task': record.get('active_task'), 'task_progress': record.get('task_progress'),
            'live': bool(self.active == record['id'] and self.thread and self.thread.is_alive()),
            'tasks': [{k: v for k, v in t.items() if k not in ('scenario', 'seeds')} | {'count': len(t['seeds']),
                'received': t['id'] in record['receipts'], 'native_job': record['jobs'].get(t['id'])} for t in plan['tasks']]}

    def get(self, key, include_report=False):
        with self.lock:
            record = self.store.get('experiment', key)
        value = self.summary(record)
        if include_report:
            cache_key = inputs.digest([record['plan']['hash'], record['receipts']])
            if cache_key not in self.report_cache:
                report = results.report(record['plan'], record['receipts'])
                if len(self.report_cache) > 10:
                    self.report_cache.clear()
                self.report_cache[cache_key] = report
            value['report'] = self.report_cache[cache_key]
        return value

    def import_results(self, key, task_id, package):
        with self.lock:
            record = self.store.get('experiment', key)
            if self.active == key and self.thread and self.thread.is_alive() and threading.current_thread() is not self.thread:
                raise ValueError('Pause this experiment before importing results manually.')
            task = next((t for t in record['plan']['tasks'] if t['id'] == task_id), None)
            if task is None:
                raise ValueError('Unknown experiment task.')
            receipt = results.ingest(task, package, record['identity'])
            expected = record['plan']['engine']
            if receipt['identity']['dll'] != expected['actual_dll_sha256'] or receipt['identity']['resources'] != expected['resource_fingerprint']:
                raise ValueError('Result engine does not match the frozen plan.')
            old = record['receipts'].get(task_id)
            if old and old['package_hash'] != receipt['package_hash']:
                old_runs = {r['seed']: r for r in old['runs']}
                new_runs = {r['seed']: r for r in receipt['runs']}
                if any(new_runs.get(s) != r for s, r in old_runs.items()):
                    raise ValueError('A repeated result conflicts with a previously accepted match.')
            record['identity'] = receipt['identity']
            record['receipts'][task_id] = receipt
            self.store.put('experiment', record)
        return self.summary(record)

    def start(self, key, workers=2):
        inputs.integer(workers, 1, 8, 'Workers')
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise ValueError('Another experiment is running. Pause it first.')
            record = self.store.get('experiment', key)
            if record['connector_url'] != self.url:
                raise ValueError('Reconnect to the original simulator URL to resume this experiment.')
            check = deepcopy(record['plan']); claimed = check.pop('hash')
            if inputs.digest(check) != claimed:
                raise ValueError('The frozen experiment was modified; create a new plan.')
            status = self.connector().ready()['engine_compatibility']
            if any(status.get(k) != v for k, v in record['plan']['engine'].items()):
                raise ValueError('Engine identity changed. Start a new experiment.')
            self.cancel_event.clear()
            self.active = key
            record.update(status='running', error=None)
            self.store.put('experiment', record)
            self.thread = threading.Thread(target=self._run, args=(key, workers), daemon=True, name='Rosebot experiments')
            self.thread.start()
        return self.summary(record)

    def cancel(self, key):
        with self.lock:
            if key != self.active:
                raise ValueError('This experiment is not running in this server. Resume it to reconnect first.')
            self.cancel_event.set()
            record = self.store.get('experiment', key)
            record['status'] = 'pausing'
            self.store.put('experiment', record)
        return {'accepted': True}

    def _update(self, key, **values):
        with self.lock:
            record = self.store.get('experiment', key)
            record.update(values)
            self.store.put('experiment', record)
            return record

    def _run(self, key, workers):
        connector = self.connector()
        try:
            record = self.store.get('experiment', key)
            for task in record['plan']['tasks']:
                if self.cancel_event.is_set():
                    break
                current = self.store.get('experiment', key)
                receipt = current['receipts'].get(task['id'])
                if receipt and not receipt['missing']:
                    continue
                job_id = current['jobs'].get(task['id'])
                recovered = bool(job_id)
                if not job_id:
                    # Never blindly retry a timed-out submission: it may have started remotely.
                    pending_name = 'Rosebot ' + key + ' ' + task['id']
                    found = [j for j in connector.request('/api/jobs?brief=1') if j.get('name') == pending_name]
                    if len(found) > 1:
                        raise ValueError('Multiple native jobs match this task. Inspect simulator history before resuming.')
                    if found:
                        job_id = found[0]['id']
                        recovered = True
                    else:
                        # Persist intent before submission for restart recovery.
                        self._update(key, active_task=task['id'])
                        job_id = connector.request('/api/run', {'scenario': task['scenario'], 'seeds': task['seeds'],
                            'workers': workers, 'event_details': False, 'name': pending_name})['id']
                    current['jobs'][task['id']] = job_id
                    self._update(key, jobs=current['jobs'])
                if recovered:
                    job = connector.request('/api/jobs/' + job_id)
                    if job['status'] not in ('queued', 'running'):
                        self.import_results(key, task['id'], connector.request('/api/jobs/' + job_id + '/export'))
                        receipt = self.store.get('experiment', key)['receipts'][task['id']]
                        if not receipt['missing']:
                            continue
                        connector.request('/api/resume', {'id': job_id, 'workers': workers})
                self._update(key, active_task=task['id'])
                cancelled = False
                while True:
                    if self.cancel_event.is_set() and not cancelled:
                        connector.request('/api/cancel', {'id': job_id})
                        cancelled = True
                    job = connector.request('/api/jobs/' + job_id)
                    self._update(key, task_progress={'completed': job['completed'], 'total': job['total'], 'stage': task['stage']})
                    if job['status'] not in ('queued', 'running'):
                        break
                    time.sleep(1)
                package = connector.request('/api/jobs/' + job_id + '/export')
                self.import_results(key, task['id'], package)
                if self.cancel_event.is_set():
                    break
                current = self.store.get('experiment', key)
                if current['receipts'][task['id']]['missing']:
                    raise ValueError('A native batch has failed or missing matches. Completed results are saved; review before resuming.')
            current = self.store.get('experiment', key)
            complete = all(t['id'] in current['receipts'] and not current['receipts'][t['id']]['missing'] for t in current['plan']['tasks'])
            self._update(key, status='complete' if complete else 'paused', active_task=None, task_progress=None)
        except Exception as error:
            self._update(key, status='interrupted', error=str(error))
        finally:
            with self.lock:
                self.active = None
