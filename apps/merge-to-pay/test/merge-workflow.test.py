"""Run the actual workflow shell against local HTTP fixtures, never the live agent.

Requires Python 3, PyYAML, bash, curl and jq. Run from the repository root:
python apps/merge-to-pay/test/merge-workflow.test.py
"""
import json
import os
from pathlib import Path
import subprocess
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = yaml.safe_load((ROOT / '.github/workflows/merge-to-pay.yml').read_text())
STEP = WORKFLOW['jobs']['notify']['steps'][0]
ENDPOINT = 'https://agent-production-8f9c2448.up.railway.app/api/agent'


class WorkflowTest(unittest.TestCase):
    def run_response(self, status, body):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                self.send_response(status)
                self.end_headers()
                self.wfile.write(body.encode())

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            script = STEP['run'].replace(ENDPOINT, f'http://127.0.0.1:{server.server_port}/api/agent')
            result = subprocess.run(['bash', '-c', script], env={**os.environ, 'REPOSITORY': 'owner/repo', 'PR_NUMBER': '42'}, capture_output=True, text=True, timeout=15)
            self.assertEqual(requests, [{'pr': 'owner/repo#42'}])
            return result
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_trigger_and_permissions(self):
        event = WORKFLOW.get('on', WORKFLOW.get(True))
        self.assertEqual(event, {'pull_request': {'types': ['closed']}})
        self.assertEqual(WORKFLOW['permissions'], {})
        self.assertEqual(WORKFLOW['jobs']['notify']['if'], 'github.event.pull_request.merged == true')
        self.assertEqual(set(STEP['env']), {'REPOSITORY', 'PR_NUMBER'})
        self.assertNotIn('${{', STEP['run'])

    def test_success_prints_result(self):
        result = self.run_response(200, '{"decision":"PAY","reason":"BOUNTY_OPEN"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"decision":"PAY"', result.stdout)
        self.assertIn('"reason":"BOUNTY_OPEN"', result.stdout)

    def test_decline_is_reported(self):
        result = self.run_response(200, '{"decision":"DECLINE","reason":"NO_BOUNTY"}')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('NO_BOUNTY', result.stdout)

    def test_agent_error_fails(self):
        self.assertNotEqual(self.run_response(200, '{"decision":"ERROR","reason":"BUSY"}').returncode, 0)

    def test_http_error_fails_without_retry(self):
        self.assertNotEqual(self.run_response(503, '{"decision":"ERROR","reason":"BUSY"}').returncode, 0)

    def test_malformed_response_fails(self):
        self.assertNotEqual(self.run_response(200, 'not json').returncode, 0)
        self.assertNotEqual(self.run_response(200, '{"decision":"PAY"}').returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
