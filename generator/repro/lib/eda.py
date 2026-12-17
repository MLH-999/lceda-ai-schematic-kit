# -*- coding: utf-8 -*-
"""lceda-pro CLI wrapper: session discovery + invoke via temp --code-file."""
import json
import os
import subprocess
import tempfile
import time


class EdaError(RuntimeError):
    pass


class Eda:
    def __init__(self, cli, session=None, default_timeout=240, checker_js=None):
        self.cli = cli
        self.session = session
        self.default_timeout = default_timeout
        self.env = dict(os.environ)
        self.env['ELECTRON_RUN_AS_NODE'] = '1'
        # readonly checker (v9.16.1) is prepended to every invoke body so `edaEsbuildExportName.lintJSON()/snapshot()`
        # is available in the command space (same trick as the previous round's run.ps1).
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ck = checker_js or os.path.join(here, 'checker', 'index.js')
        self.checker_prefix = open(ck, encoding='utf-8').read() if os.path.exists(ck) else ''

    def list_sessions(self):
        r = subprocess.run([self.cli, 'session', 'list'], capture_output=True, timeout=90, env=self.env)
        txt = r.stdout.decode('utf-8', 'replace')
        i = txt.find('{"ok"')
        if i < 0:
            raise EdaError('session list failed: ' + txt[:300] + r.stderr.decode('utf-8', 'replace')[:300])
        return json.loads(txt[i:]).get('value', [])

    def resolve_session(self):
        if self.session:
            for s in self.list_sessions():
                if s.get('sessionId') == self.session and s.get('status') == 'alive':
                    return self.session
            raise EdaError('configured session %s is not alive' % self.session)
        for s in self.list_sessions():
            if s.get('status') == 'alive':
                self.session = s['sessionId']
                return self.session
        raise EdaError('no alive lceda-pro session (open one with: lceda-pro open)')

    def invoke(self, code, timeout=None, label='stage'):
        """Run async-function-body `code` in the EDA render; returns (value, elapsed_sec)."""
        timeout = timeout or self.default_timeout
        fd, path = tempfile.mkstemp(prefix='lceda_stage_', suffix='.js')
        try:
            code = self.checker_prefix + '\n' + code
            os.write(fd, code.encode('utf-8'))
            os.close(fd)
            t0 = time.time()
            try:
                r = subprocess.run([self.cli, 'invoke', '--session', self.session, '--timeout', str(int(timeout * 1000)),
                                    '--code-file', path], capture_output=True, timeout=timeout + 90, env=self.env)
            except subprocess.TimeoutExpired:
                raise EdaError('invoke %s: CLI subprocess timeout after %ss' % (label, timeout + 90))
            dt = time.time() - t0
            txt = r.stdout.decode('utf-8', 'replace') + '\n' + r.stderr.decode('utf-8', 'replace')
            i = txt.find('{"ok"')
            if i < 0:
                raise EdaError('invoke %s: no JSON (rc=%s): %s' % (label, r.returncode, txt[:500]))
            try:
                j, _end = json.JSONDecoder().raw_decode(txt[i:])
            except Exception as e:
                try:
                    open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'out', '_badjson_%s.txt' % label), 'w', encoding='utf-8').write(txt)
                except Exception:
                    pass
                raise EdaError('invoke %s: bad JSON: %s | raw=%s' % (label, str(e)[:160], txt[:260].replace('\n', ' ')))
            if not j.get('ok'):
                raise EdaError('invoke %s: %s' % (label, json.dumps(j.get('error'), ensure_ascii=False)[:500]))
            return j.get('value'), dt
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
