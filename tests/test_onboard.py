import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from dtp import onboard as ob
from dtp import local
import workflow


class Onboarding(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'checkout with spaces'
        self.root.mkdir()
        self.enterContext(patch.dict(os.environ, HOME=tmp.name, CODEX_HOME=str(self.root / '.codex')))
        self.output = self.enterContext(patch('sys.stdout', new_callable=io.StringIO))
        (self.root / 'profile.example.json').write_text('{"printer":"P2S", "custom":7}')
        local.setup(self.root)

    def test_clients(self):
        for client in ob.CLIENTS:
            path = ob.config_path(self.root, client)
            path.parent.mkdir(parents=True, exist_ok=True)
            existing = ('# preserve\n[other]\nkey = 42\n' if client == 'codex'
                        else '{"other":{"key":42},"mcpServers":{"third":{"command":"keep"}}}')
            path.write_text(existing)
            ob.configure(self.root, client, 'design-to-print')
            self.assertEqual(path.read_text(), existing)
            ob.configure(self.root, client, 'design-to-print', apply=True)
            saved, data, servers = ob.read_config(path, client)
            self.assertEqual(data['other']['key'], 42)
            self.assertEqual(servers['design-to-print']['args'][1], str(self.root / 'client_bridge.py'))
            self.assertNotIn('BAMBU_TOKEN', saved)
            if client != 'codex':
                self.assertEqual(servers['third']['command'], 'keep')
            else:
                self.assertTrue(saved.startswith(existing))
            ob.configure(self.root, client, 'design-to-print', apply=True)
            self.assertEqual(saved, path.read_text())
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_bad_config(self):
        file = ob.config_path(self.root, 'claude-code')
        file.write_text('{')
        with self.assertRaises(ValueError):
            ob.configure(self.root, 'claude-code', 'design-to-print', apply=True)
        self.assertEqual(file.read_text(), '{')

    def test_printer_preserves_extras_and_cancel(self):
        path = self.root / 'local/profile.json'
        original = path.read_bytes()
        for choice in ('n', 'y'):
            with patch('builtins.input', side_effect=['', 'Machine', '.4', 'Surface', 'Plastic', 'Process', choice]):
                ob.printer(self.root)
            if choice == 'n':
                self.assertEqual(original, path.read_bytes())
        self.assertFalse(local.missing(local.context(self.root)))
        self.assertEqual(json.loads(path.read_text())['custom'], 7)

    def test_private_prompts(self):
        self.enterContext(patch('sys.stdin.isatty', return_value=True))
        self.enterContext(patch('subprocess.run', return_value=subprocess.CompletedProcess([], 0)))
        secret = self.enterContext(patch('getpass.getpass', side_effect=['fixture']*3))
        for answers in (['n'], ['y','n'], ['y','y','n']):
            with patch('builtins.input', side_effect=answers):
                ob.connection(self.root)
            secret.assert_not_called()
        with patch('builtins.input', side_effect=['y','y','y']):
            ob.connection(self.root)
        path = self.root / 'local/connection.json'
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn('fixture', self.output.getvalue())
        self.assertNotIn('fixture', str(ob.diagnostics(self.root)))
        self.assertNotIn('fixture', (self.root / 'local/profile.json').read_text())
        with self.assertRaises(ValueError):
            ob.connection(self.root)

    def test_live_and_headless(self):
        with patch('os.access', return_value=True):
            for client, port in [('codex', 9876), ('claude-code', None)]:
                ob.configure(self.root, client, 'solidcraft', port, True)
                _, _, servers = ob.read_config(ob.config_path(self.root, client), client)
                args = servers['solidcraft']['args']
                self.assertIn('127.0.0.1:9876' if port else '--headless', args)
                self.assertIn(str(self.root / 'jobs'), args)
        with self.assertRaises(ValueError):
            ob.probe(0)

    def test_bambu_registration_and_model_check(self):
        import client_bridge
        with patch('shutil.which', return_value='/fixture/bin/npx'):
            ob.configure(self.root, 'claude-code', 'bambu-printer', apply=True)
        _, _, servers = ob.read_config(self.root / '.mcp.json', 'claude-code')
        self.assertEqual(servers['bambu-printer']['args'][-1], '/fixture/bin/npx')
        with patch.object(client_bridge, 'ROOT', self.root), patch('os.chdir'), patch('os.execve') as execute:
            data = dict(BAMBU_MODEL='a1', BAMBU_SERIAL='dummy', BAMBU_TOKEN='dummy', PRINTER_HOST='dummy')
            path = self.root / 'local/connection.json'
            path.write_text(json.dumps(data))
            path.chmod(0o600)
            with self.assertRaises(ValueError):
                client_bridge.bambu('/fixture/bin/npx')
            data['BAMBU_MODEL'] = 'p2s'
            path.write_text(json.dumps(data))
            client_bridge.bambu('/fixture/bin/npx')
            self.assertNotIn('dummy', str(execute.call_args.args[1]))
            self.assertEqual(execute.call_args.args[2]['BAMBU_MODEL'], 'p2s')

    def test_bridge(self):
        requests = [('initialize', {'protocolVersion':'2025-03-26'}), ('tools/list', {}),
                    ('tools/call', {'name':'dtp_guide'}), ('tools/call', {'name':'dtp_doctor',
                     'arguments': {'name':'../other'}}), ('tools/call', {'name':'print'})]
        lines = [json.dumps(dict(jsonrpc='2.0', id=i, method=m, params=p))
                 for i,(m,p) in enumerate(requests)]
        proc = subprocess.run([sys.executable, '-I', workflow.ROOT / 'client_bridge.py', 'design-to-print'],
                              input='\n'.join(lines)+'\n', text=True, capture_output=True, check=True,
                              cwd=self.root, timeout=10)
        results = [json.loads(row)['result'] for row in proc.stdout.splitlines()]
        self.assertEqual(results[0]['protocolVersion'], '2025-03-26')
        self.assertIn('dtp_experiment', {t['name'] for t in results[1]['tools']})
        self.assertIn('Design to print', results[2]['content'][0]['text'])
        self.assertTrue(results[3]['isError'])
        self.assertTrue(results[4]['isError'])
