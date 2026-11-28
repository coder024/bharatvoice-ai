import os

def _b(name: str, default: str) -> bool:
    return os.getenv(name, default).lower() in ("1", "true", "yes")

SARVAM_API_KEY = os.getenv("SARVAM_API_KEY", "")
SARVAM_BASE = os.getenv("SARVAM_BASE_URL", "https://api.sarvam.ai")
# Mock mode = rule-based NLU, template replies, no audio. Lets you run/test with zero API keys.
MOCK = _b("SARVAM_MOCK", "true")
LLM_MODEL = os.getenv("SARVAM_LLM_MODEL", "sarvam-30b")
STT_MODEL = os.getenv("SARVAM_STT_MODEL", "saaras:v3")
TTS_MODEL = os.getenv("SARVAM_TTS_MODEL", "bulbul:v3")
TTS_SPEAKER = os.getenv("SARVAM_TTS_SPEAKER", "shubh")

BANK_API_URL = os.getenv("BANK_API_URL", "http://localhost:8080")
REDIS_URL = os.getenv("REDIS_URL", "")
KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "")

ASR_MIN_CONF = float(os.getenv("ASR_MIN_CONF", "0.55"))
BANK_TIMEOUT_S = float(os.getenv("BANK_TIMEOUT_S", "2.5"))
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "6"))
SESSION_TTL_S = int(os.getenv("SESSION_TTL_S", "1800"))
