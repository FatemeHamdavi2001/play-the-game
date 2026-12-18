"""Integration checks against a disposable instance, never the live database."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen


class AccessTest(unittest.TestCase):
    def setUp(self):
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        self.password = secrets.token_urlsafe(24)
        app = subprocess.Popen(
            [sys.executable, '-u', '-c', '''
from src.server import ThreadingHTTPServer, H
srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
print('listen:', srv.server_port)
srv.serve_forever()
'''], cwd=Path(__file__).resolve().parents[1], stdout=subprocess.PIPE, text=True,
            env=dict(os.environ, DATA_DIR=data.name, ADMIN_PASSWORD=self.password,
                     SECRET_KEY=secrets.token_hex(32)),
        )
        self.addCleanup(app.stdout.close)
        self.addCleanup(app.wait, 5)
        self.addCleanup(app.terminate)
        for line in app.stdout:
            if line.startswith('listen:'):
                self.base = 'http://127.0.0.1:' + line.split()[1] + '/api/'
                break
        else:
            self.fail('server failed to start')

    def api(self, path, body=None, token=None, status=200):
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        data = None if body is None else json.dumps(body).encode()
        try:
            response = urlopen(Request(self.base + path, data, headers), timeout=5)
        except HTTPError as err:
            response = err
        with response:
            self.assertEqual(response.status, status, path)
            return json.load(response)

    def test_shared_login_and_stage(self):
        for route in ('active', 'scores', 'profile', 'my-stage', 'topics', 'me'):
            self.api(route, status=401)
        self.api('begin-round', {}, status=401)
        account = dict(username='Admin', first_name='سارا', last_name='آزمایشی',
                       student_id='40111111', phone='09120000000', major='ریاضی',
                       password=secrets.token_hex(12) + 'aA1')
        self.api('register', account, status=409)
        self.api('login', account, status=401)
        admin = self.api('login', dict(username='admin', password=self.password))
        self.assertEqual(admin['role'], 'admin')
        account['username'] = 'student'
        player = self.api('register', account)['player_token']
        self.api('admin/active', {}, player, 403)
        self.api('admin/active', dict(mode='predict', stage=3, lang='py', open=1), admin['token'])
        self.assertEqual(self.api('active', token=player)['mode'], 'predict')
        game = self.api('begin-round', {}, player)
        answer = dict(round_token=game['round_token'], choice=game['choices'].index('[2, 4, 6]'))
        self.api('finish-round', answer, status=401)
        self.assertTrue(self.api('finish-round', answer, player)['win'])
        self.api('finish-round', answer, player, 409)
        self.api('begin-round', {}, player, 403)
        self.assertEqual(len(self.api('scores', token=player)), 1)
        self.api('admin/active', dict(mode='sort', stage=4, open=1), admin['token'])
        self.assertEqual(self.api('scores', token=player), [])
        self.assertEqual(self.api('begin-round', {}, player)['mode'], 'sort')
