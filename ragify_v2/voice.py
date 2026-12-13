from io import BytesIO
from wave import Error as WaveError, open as open_wave

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field


MAX_AUDIO_BYTES = 1_024_000
MAX_AUDIO_SECONDS = 30


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class SmallestVoice:
    def __init__(self, key: str, voice: str = "meher", language: str = "en"):
        self.key = key.strip()
        self.voice = voice
        self.language = language

    @property
    def enabled(self):
        return bool(self.key)

    async def post(self, endpoint, **kwargs):
        try:
            async with httpx.AsyncClient(
                base_url="https://api.smallest.ai/waves/v1/",
                timeout=httpx.Timeout(25, connect=5),
                headers={"Authorization": f"Bearer {self.key}"},
            ) as client:
                response = await client.post(endpoint, **kwargs)
                response.raise_for_status()
                return response
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            if code in (401, 403):
                raise HTTPException(502, "Smallest AI rejected access. Check the voice API key and permissions.") from exc
            if code in (402, 429):
                raise HTTPException(503, "Smallest AI is limited by account usage or rate. Try later.") from exc
            raise HTTPException(502, "Smallest AI could not process the voice request.") from exc
        except httpx.HTTPError as exc:
            raise HTTPException(503, "Smallest AI is unreachable. You can continue typing.") from exc


def validate_recording(audio):
    try:
        with open_wave(BytesIO(audio), "rb") as wav:
            if (
                wav.getnchannels() == 1
                and wav.getsampwidth() == 2
                and wav.getframerate() == 16000
                and 0 < wav.getnframes() <= 16000 * MAX_AUDIO_SECONDS
                and len(wav.readframes(wav.getnframes())) == wav.getnframes() * 2
            ):
                return
    except (WaveError, EOFError):
        pass
    raise HTTPException(415, "Send up to 30 seconds of mono PCM WAV audio at 16 kHz.")


def voice_routes(provider: SmallestVoice):
    router = APIRouter(prefix="/v2/voice")

    def check_enabled():
        if not provider.enabled:
            raise HTTPException(503, "Voice is off. Set SMALLEST_API_KEY on the backend to enable it.")

    @router.post("/transcribe")
    async def transcribe(request: Request):
        check_enabled()
        if request.headers.get("content-type", "").split(";", 1)[0] != "audio/wav":
            raise HTTPException(415, "Expected audio/wav.")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_AUDIO_BYTES:
                raise HTTPException(413, "The recording is too large.")
            body.extend(chunk)
        validate_recording(body)
        response = await provider.post(
            "stt/",
            params={"model": "pulse", "language": provider.language},
            headers={"Content-Type": "application/octet-stream"},
            content=bytes(body),
        )
        try:
            text = response.json()["transcription"]
            if not isinstance(text, str):
                raise ValueError("Invalid transcript")
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(502, "Smallest AI returned an invalid transcript.") from exc
        return {"text": text.strip(), "provider": "smallest"}

    @router.post("/speak")
    async def speak(request: SpeechRequest):
        check_enabled()
        text = request.text.strip()
        if not text:
            raise HTTPException(422, "Enter text to read aloud.")
        response = await provider.post(
            "tts",
            headers={"Accept": "audio/mpeg"},
            json={
                "model": "lightning_v3.1_pro",
                "voice_id": provider.voice,
                "output_format": "mp3",
                "sample_rate": 24000,
                "text": text,
            },
        )
        kind = response.headers.get("content-type", "").split(";", 1)[0]
        if not response.content or kind not in {"audio/mpeg", "audio/mp3", "application/octet-stream"}:
            raise HTTPException(502, "Smallest AI returned invalid audio.")
        return Response(response.content, media_type="audio/mpeg", headers={"Cache-Control": "no-store"})

    return router
