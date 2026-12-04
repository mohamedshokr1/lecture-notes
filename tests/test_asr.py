import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from lecturenotes.asr import AsrError, transcribe

WHISPER = {"text": " المحاضرة النهاردة عن الخلية"}
DEEPGRAM = {
    "results": {
        "channels": [
            {
                "alternatives": [
                    {
                        "transcript": "المحاضرة النهاردة عن الخلية",
                        "paragraphs": {
                            "paragraphs": [
                                {"sentences": [{"text": "المحاضرة النهاردة عن الخلية"}]},
                                {"sentences": [{"text": "وبعدين الغشاء البلازمي"}]},
                            ]
                        },
                    }
                ]
            }
        ]
    }
}


class FakeAsr(BaseHTTPRequestHandler):
    responses = {}

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        self.rfile.read(length)
        payload = FakeAsr.responses.get(self.path.split("?")[0])
        if payload is None:
            self.send_error(404)
            return
        data = json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class TestTranscribe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeAsr)
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}/v1"
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        FakeAsr.responses = {"/v1/audio/transcriptions": WHISPER, "/v1/listen": DEEPGRAM}
        cls.file = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        cls.file.write(b"RIFF" + b"\x00" * 50)
        cls.file.close()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        Path(cls.file.name).unlink(missing_ok=True)

    def test_whisper_style(self):
        text = transcribe(self.file.name, provider="groq", api_key="k", base_url=self.base)
        self.assertEqual(text, "المحاضرة النهاردة عن الخلية")

    def test_deepgram_keeps_paragraphs(self):
        text = transcribe(self.file.name, provider="deepgram", api_key="k", base_url=self.base)
        self.assertEqual(text, "المحاضرة النهاردة عن الخلية\n\nوبعدين الغشاء البلازمي")

    def test_missing_key(self):
        with self.assertRaises(AsrError):
            transcribe(self.file.name, provider="deepgram", api_key="", base_url=self.base)


if __name__ == "__main__":
    unittest.main()
