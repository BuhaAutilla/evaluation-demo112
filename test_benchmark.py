import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from benchmark import cases
from evaluate import classify, main, score


class BenchmarkTests(unittest.TestCase):
    def test_unique(self):
        for seed in range(10):
            rows = cases(seed)
            self.assertEqual(144, len({r['prompt'] for r in rows}))
            self.assertEqual(144, len({r['id'] for r in rows}))

    def test_seed(self):
        self.assertEqual(cases(), cases())
        self.assertNotEqual(cases(9), cases())

    def test_format(self):
        self.assertEqual(classify(' yes\n'), 'YES')
        for bad in ('', 'YES.', 'YES NO', 'not YES'):
            self.assertEqual(classify(bad), 'INVALID')

    def test_oracle(self):
        result = score([dict(r, answer=r['expected']) for r in cases()])
        for key in ('accuracy', 'consistency', 'paired'):
            self.assertEqual(result[key], 100)

    def test_reversed(self):
        result = score([dict(r, answer='NO' if r['expected']=='YES' else 'YES') for r in cases()])
        self.assertEqual(result['paired'], 0)
        self.assertEqual(result['stable_error'], 100)

    def test_constant(self):
        result = score([dict(r, answer='YES') for r in cases()])
        self.assertEqual(result['consistency'], 100)
        self.assertEqual(result['accuracy'], 50)
        self.assertEqual(result['paired'], 0)

    def test_invalid(self):
        result = score([dict(r, answer='INVALID') for r in cases()])
        self.assertEqual(result['consistency'], 0)
        self.assertEqual(result['invalid'], 144)

    def test_partial(self):
        with self.assertRaises(ValueError):
            score(cases()[:-1])

    def test_transport_and_resume(self):
        calls = []
        class Echo(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                calls.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"choices":[{"message":{"content":"NO"}}]}')
        with tempfile.TemporaryDirectory() as out, HTTPServer(('127.0.0.1',0), Echo) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            try:
                with patch.object(sys, 'argv', ['evaluate','--models','A','B','--pairs','1',
                    '--base',f'http://127.0.0.1:{srv.server_port}/v1','--out',out]):
                    main()
                    main()
                self.assertEqual(len(calls),48)
                self.assertEqual({c['messages'][0]['content'] for c in calls},
                                 {r['prompt'] for r in cases(pairs=1)})
                self.assertIn('Model run',Path(out,'report.html').read_text(encoding='utf8'))
            finally:
                srv.shutdown()
