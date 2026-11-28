"""Thin Sarvam client (STT / LLM / TTS). Model names are env-configurable because Sarvam rotates them -
check https://docs.sarvam.ai/api/changelog before deploying."""
import base64
from dataclasses import dataclass
import httpx
from . import config
from .templates import TTS_CODES

@dataclass
class STTResult:
    text: str
    language: str | None   # BCP-47 e.g. hi-IN
    confidence: float

class SarvamError(Exception): ...

class SarvamClient:
    def __init__(self, http: httpx.AsyncClient | None = None):
        self.http = http or httpx.AsyncClient(base_url=config.SARVAM_BASE, timeout=config.LLM_TIMEOUT_S)
        self.h = {"api-subscription-key": config.SARVAM_API_KEY}

    async def stt(self, audio: bytes, filename: str = "audio.wav", content_type: str = "audio/wav") -> STTResult:
        if config.MOCK:                      # mock: the "audio" is just UTF-8 text
            return STTResult(audio.decode("utf-8", "ignore"), None, 1.0)
        try:
            r = await self.http.post("/speech-to-text", headers=self.h, files={"file": (filename, audio, content_type)},
                                     data={"model": config.STT_MODEL, "mode": "transcribe"})
            r.raise_for_status(); j = r.json()
        except httpx.HTTPError as e:
            raise SarvamError(f"stt failed: {e}") from e
        text = (j.get("transcript") or "").strip()
        # Sarvam may not return a per-utterance confidence; use language_probability when present, else a weak heuristic.
        conf = j.get("language_probability")
        if conf is None: conf = 0.0 if not text else 1.0 if len(text) > 3 else 0.5
        return STTResult(text, j.get("language_code"), float(conf))

    async def chat(self, messages: list[dict], max_tokens: int = 300, temperature: float = 0.1) -> str:
        try:
            r = await self.http.post("/v1/chat/completions", headers=self.h, json={
                "model": config.LLM_MODEL, "messages": messages, "temperature": temperature, "max_tokens": max_tokens})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"] or ""
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise SarvamError(f"llm failed: {e}") from e

    async def tts(self, text: str, lang: str) -> bytes:
        if config.MOCK: return b""
        try:
            r = await self.http.post("/text-to-speech", headers=self.h, json={
                "text": text, "target_language_code": TTS_CODES.get(lang, "en-IN"),
                "speaker": config.TTS_SPEAKER, "model": config.TTS_MODEL})
            r.raise_for_status()
            return base64.b64decode(r.json()["audios"][0])
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise SarvamError(f"tts failed: {e}") from e
