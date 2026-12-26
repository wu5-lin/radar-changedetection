import http.client
import io
import json
import threading
import unittest
from unittest.mock import patch

import relay


class RelayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = relay.ThreadingHTTPServer(("127.0.0.1", 0), relay.Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        relay.TOKEN = "x" * 32
        relay.feed = (0, b"")
        relay.translate_title.cache_clear()
        for history in relay.requests.values():
            history.clear()
        mock = patch("relay.urllib.request.urlopen", side_effect=OSError("private detail"))
        self.remote = mock.start()
        self.addCleanup(mock.stop)

    def get(self, path="/tr/translate?q=test", token=None):
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=3)
        try:
            headers = {} if token is None else {"Authorization": "Bearer " + token}
            conn.request("GET", path, headers=headers)
            response = conn.getresponse()
            self.assertEqual(response.getheader("Cache-Control"), "no-store")
            return response.status, response.read()
        finally:
            conn.close()

    def test_access(self):
        self.assertEqual(self.get()[0], 401)
        self.assertEqual(self.get(token="wrong")[0], 401)
        self.assertEqual(self.get("/tr/other/translate")[0], 404)
        self.assertEqual(self.get("/tr/translate?q=" + "x"*1501, relay.TOKEN)[0], 400)
        relay.TOKEN = ""
        self.assertEqual(self.get()[0], 503)
        self.remote.assert_not_called()

    def test_error_privacy(self):
        self.assertEqual(self.get(token=relay.TOKEN), (502, b""))

    def test_rate_and_privacy(self):
        self.remote.side_effect = lambda *a, **kw: io.BytesIO(b'[[["ok"]]]')
        for i in range(30):
            status, data = self.get(token=relay.TOKEN)
            self.assertEqual(status, 200)
            self.assertEqual(json.loads(data), {"zh": "ok"})
        self.assertEqual(self.get(token=relay.TOKEN)[0], 429)
        self.assertEqual(relay.translate_title.cache_info().currsize, 0)
        self.assertEqual(self.remote.call_count, 30)

    def test_feed(self):
        self.remote.side_effect = [
            io.BytesIO(b"<rss><channel><item><title>Hello</title></item></channel></rss>"),
            io.BytesIO(b'[[["translated"]]]'),
        ]
        result = self.get("/tr/radar-zh.xml")
        self.assertEqual(result[0], 200)
        self.assertIn(b"translated", result[1])
        self.assertEqual(result, self.get("/tr/radar-zh.xml"))
        self.assertEqual(self.remote.call_count, 2)
