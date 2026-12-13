import json
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from wave import open as open_wave

import httpx
from fastapi.testclient import TestClient

from ragify_v2.main import create_app
from ragify_v2.retrieval import Ollama
from ragify_v2.voice import SmallestVoice


def recording():
    buffer = BytesIO()
    with open_wave(buffer, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\x00" * 3200)
    return buffer.getvalue()


class VoiceTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "index.db"
        self.ollama = Ollama("http://127.0.0.1:11434", "unused", "unused")

    def test_disabled_without_backend_key(self):
        with TestClient(create_app(self.path, self.ollama)) as client:
            self.assertFalse(client.get("/v2/health").json()["voice_enabled"])
            self.assertEqual(client.post("/v2/voice/speak", json={"text": "Hello"}).status_code, 503)
            self.assertEqual(client.post("/v2/voice/transcribe").status_code, 503)

    def test_transcription_and_audio_provider_contract(self):
        audio = recording()
        requests = []

        async def provider(request):
            requests.append(request)
            self.assertEqual(request.url.host, "api.smallest.ai")
            self.assertEqual(request.headers["authorization"], "Bearer test-credential")
            if request.url.path.endswith("/stt/"):
                self.assertEqual(request.url.params["model"], "pulse")
                self.assertEqual(request.headers["content-type"], "application/octet-stream")
                self.assertEqual(await request.aread(), audio)
                return httpx.Response(200, json={"transcription": "  Where is cobalt?  "})
            self.assertEqual(request.url.path, "/waves/v1/tts")
            form = json.loads(await request.aread())
            self.assertEqual(form["model"], "lightning_v3.1_pro")
            self.assertEqual(form["text"], "Cabinet seven.")
            self.assertEqual(form["output_format"], "mp3")
            return httpx.Response(200, content=b"mock MP3", headers={"content-type": "audio/mpeg"})

        with (
            patch.object(httpx.AsyncHTTPTransport, "handle_async_request", side_effect=provider),
            TestClient(create_app(self.path, self.ollama, voice=SmallestVoice("test-credential"))) as client,
        ):
            health = client.get("/v2/health").json()
            self.assertTrue(health["voice_enabled"])
            self.assertNotIn("test-credential", repr(health))
            self.assertEqual(client.post("/v2/voice/transcribe", content=b"broken",
                                         headers={"Content-Type": "audio/wav"}).status_code, 415)
            response = client.post("/v2/voice/transcribe", content=audio,
                                   headers={"Content-Type": "audio/wav"})
            self.assertEqual(response.json()["text"], "Where is cobalt?")
            response = client.post("/v2/voice/speak", json={"text": "Cabinet seven."})
            self.assertEqual(response.content, b"mock MP3")
            self.assertEqual(response.headers["Content-Type"], "audio/mpeg")
            self.assertEqual(response.headers["Cache-Control"], "no-store")
            self.assertEqual(len(requests), 2)

    def test_provider_auth_failure_keeps_workspace_available(self):
        async def invalid_key(request):
            return httpx.Response(401, json={"detail": "private provider response"})

        with (
            patch.object(httpx.AsyncHTTPTransport, "handle_async_request", side_effect=invalid_key),
            TestClient(create_app(self.path, self.ollama, voice=SmallestVoice("test"))) as client,
        ):
            response = client.post("/v2/voice/speak", json={"text": "Test"})
            self.assertEqual(response.status_code, 502)
            self.assertNotIn("private provider response", response.text)
            self.assertEqual(client.post("/v2/query", json={"question": "Where?", "document_ids": []}).status_code, 200)
