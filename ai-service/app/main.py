import asyncio, base64, json, time
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from prometheus_client import make_asgi_app
from . import config, events, metrics, nlu
from .agent import Agent
from .bank_client import BankClient
from .memory import SessionStore
from .sarvam import SarvamClient, SarvamError

state: dict = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    sarvam = SarvamClient()
    store = SessionStore(config.REDIS_URL, config.SESSION_TTL_S)
    state.update(sarvam=sarvam, agent=Agent(BankClient(), store, llm=None if config.MOCK else sarvam, asr_min_conf=config.ASR_MIN_CONF))
    await events.start_kafka(config.KAFKA_BOOTSTRAP)
    yield
    await events.stop_kafka()

app = FastAPI(title="BharatVoice AI Orchestrator", version="0.1.0", lifespan=lifespan)
app.mount("/metrics", make_asgi_app())

class StartCall(BaseModel): phone: str
class TextTurn(BaseModel): text: str; asr_confidence: float = 1.0

@app.get("/health")
async def health(): return {"status": "ok", "mock_mode": config.MOCK}

@app.post("/v1/calls")
async def start_call(body: StartCall):
    sid, greeting = await state["agent"].start(body.phone)
    return {"session_id": sid, "greeting": greeting}

@app.post("/v1/calls/{sid}/text")
async def text_turn(sid: str, body: TextTurn):
    try: r = await state["agent"].handle_turn(sid, body.text, body.asr_confidence)
    except KeyError: raise HTTPException(404, "unknown or expired session")
    return r.to_dict()

@app.post("/v1/calls/{sid}/audio")
async def audio_turn(sid: str, file: UploadFile = File(...)):
    """audio in -> STT -> agent -> TTS -> audio out (base64 WAV). Returns per-stage timings for latency analysis."""
    sarvam, agent = state["sarvam"], state["agent"]
    t0 = time.perf_counter()
    try: stt = await sarvam.stt(await file.read(), file.filename or "audio.wav", file.content_type or "audio/wav")
    except SarvamError: stt = None
    t1 = time.perf_counter()
    try:
        r = await agent.handle_turn(sid, stt.text if stt else "", stt.confidence if stt else 0.0, stt.language if stt else None)
    except KeyError: raise HTTPException(404, "unknown or expired session")
    t2 = time.perf_counter()
    audio = b""
    try: audio = await sarvam.tts(r.reply_text, r.language)
    except SarvamError: pass                       # degrade to text-only; the telephony layer can use its own TTS
    t3 = time.perf_counter()
    for stage, v in (("stt", t1 - t0), ("tts", t3 - t2), ("total", t3 - t0)): metrics.observe(stage, v)
    return {**r.to_dict(), "transcript": nlu.redact(stt.text) if stt else "", "audio_base64": base64.b64encode(audio).decode(),
            "timings_ms": {"stt": int((t1 - t0) * 1000), "agent": int((t2 - t1) * 1000), "tts": int((t3 - t2) * 1000), "total": int((t3 - t0) * 1000)}}

@app.get("/v1/events")
async def event_stream():
    q = events.subscribe()
    async def gen():
        try:
            while True:
                ev = await q.get()
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        finally: events.unsubscribe(q)
    return StreamingResponse(gen(), media_type="text/event-stream")

app.mount("/dashboard", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="dashboard")
