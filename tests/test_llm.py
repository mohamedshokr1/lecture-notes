import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from lecturenotes.llm import Client, LLMError, parse_json


class FakeModel(BaseHTTPRequestHandler):
    answers = []
    requests = []

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        FakeModel.requests.append({"path": self.path, "body": body})
        text = FakeModel.answers.pop(0) if FakeModel.answers else "{}"
        payload = json.dumps(
            {"choices": [{"message": {"role": "assistant", "content": text}}]}
        ).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):
        pass


class TestParse(unittest.TestCase):
    def test_plain_json(self):
        self.assertEqual(parse_json('{"a": 1}')["a"], 1)

    def test_fenced_json(self):
        self.assertEqual(parse_json('```json\n{"a": 2}\n```')["a"], 2)

    def test_json_with_chatter_around_it(self):
        self.assertEqual(parse_json('تمام، ده الرد:\n{"a": 3}\nبالتوفيق')["a"], 3)

    def test_not_json(self):
        with self.assertRaises(ValueError):
            parse_json("مفيش JSON هنا")


class TestClient(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeModel)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}/v1"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        FakeModel.answers = []
        FakeModel.requests = []

    def test_json_answer(self):
        FakeModel.answers = ['{"title": "ت", "summary": [], "key_points": [], "questions": []}']
        client = Client(provider="openai", model="test", api_key="k", base_url=self.base)
        data = client.chat_json([{"role": "user", "content": "hi"}])
        self.assertEqual(data["title"], "ت")
        self.assertEqual(client.calls, 1)

    def test_retries_when_answer_is_not_json(self):
        FakeModel.answers = ["معلش مش JSON", '{"title": "ب"}']
        client = Client(provider="openai", model="test", api_key="k", base_url=self.base)
        data = client.chat_json([{"role": "user", "content": "hi"}])
        self.assertEqual(data["title"], "ب")
        self.assertEqual(client.calls, 2)
        self.assertEqual(len(FakeModel.requests[-1]["body"]["messages"]), 3)

    def test_gives_up_after_attempts(self):
        FakeModel.answers = ["لا", "لا", "لا"]
        client = Client(provider="openai", model="test", api_key="k", base_url=self.base)
        with self.assertRaises(LLMError):
            client.chat_json([{"role": "user", "content": "hi"}])

    def test_no_key_means_no_auth_header(self):
        FakeModel.answers = ['{"title": "ج"}']
        client = Client(provider="openai", model="test", api_key="", base_url=self.base)
        client.chat_json([{"role": "user", "content": "hi"}])
        self.assertEqual(client.api_key, "")


if __name__ == "__main__":
    unittest.main()
