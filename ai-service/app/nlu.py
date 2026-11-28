"""Language detection, PII redaction and a deterministic rule-based intent classifier (also the LLM's fallback)."""
import re

INTENTS = ["last_transaction", "balance", "emi_schedule", "loan_info", "payment_reminder",
           "service_request", "transfer", "human_handoff", "greeting", "unknown"]

_DEV = re.compile(r"[\u0900-\u097F]")
_TEL = re.compile(r"[\u0C00-\u0C7F]")
_HI_WORDS = {"mera", "meri", "mujhe", "kya", "hai", "tha", "kitna", "kitne", "paisa", "paise", "batao", "bataiye",
             "karo", "kar", "do", "nahi", "haan", "aap", "mere", "khata", "bhejna", "bhej", "kab", "kaise", "chahiye"}
_TE_WORDS = {"naku", "nenu", "enta", "undi", "ledu", "avunu", "cheyandi", "cheppandi", "kavali", "na", "mee",
             "naa", "ela", "eppudu", "pampandi", "chupinchu", "entha"}
_STT = {"hi-IN": "hi", "te-IN": "te", "en-IN": "en", "en-US": "en"}

def detect_language(text: str, stt_lang: str | None = None) -> str | None:
    if _TEL.search(text): return "te"
    if _DEV.search(text): return "hi"
    toks = set(re.findall(r"[a-z]+", text.lower()))
    hi, te = len(toks & _HI_WORDS), len(toks & _TE_WORDS)
    if te > hi and te >= 1: return "te"
    if hi >= 1: return "hi"
    if stt_lang in _STT: return _STT[stt_lang]
    return "en" if toks else None

def redact(text: str) -> str:
    """Remove digit runs (PINs, account/card numbers, OTPs) before anything is logged, stored or published."""
    return re.sub(r"\d(?:[\s-]?\d){3,}", "[REDACTED]", text)

def _has(text: str, words: list[str]) -> bool:
    for w in words:
        if w.isascii():
            if re.search(rf"(?<![a-z]){re.escape(w)}(?![a-z])", text): return True
        elif w in text: return True
    return False

_RULES = [
 ("human_handoff", ["human", "agent", "representative", "executive", "insaan", "adhikari", "इंसान", "अधिकारी", "प्रतिनिधि", "मनిషి", "మనిషి", "ఏజెంట్", "ప్రతినిధి"]),
 ("transfer", ["transfer", "send money", "bhej", "bhejna", "भेज", "ट्रांसफर", "పంపు", "పంపండి", "ట్రాన్స్‌ఫర్", "pampandi"]),
 ("payment_reminder", ["reminder", "remind", "yaad", "याद", "రిమైండర్", "గుర్తు"]),
 ("emi_schedule", ["emi", "instalment", "installment", "kist", "किस्त", "ईएमआई", "ఈఎంఐ", "కిస్తీ"]),
 ("loan_info", ["loan", "लोन", "ऋण", "లోన్", "రుణం"]),
 ("balance", ["balance", "बैलेंस", "बैलन्स", "शेष", "బ్యాలెన్స్", "బ్యాలన్స్", "kitna paisa", "kitne paise", "entha undi"]),
 ("last_transaction", ["transaction", "txn", "statement", "लेनदेन", "ट्रांजैक्शन", "లావాదేవీ", "ట్రాన్సాక్షన్", "lavadevi"]),
 ("service_request", ["complaint", "shikayat", "request", "block", "cheque", "शिकायत", "ब्लॉक", "చెక్", "ఫిర్యాదు", "బ్లాక్"]),
]

def classify_rules(text: str) -> tuple[str, dict]:
    t = text.lower()
    for intent, words in _RULES:
        if _has(t, words):
            return intent, _slots(intent, text)
    toks = [w.strip(".,!?।") for w in t.split()]
    if toks and len(toks) <= 3 and toks[0] in {"hi", "hello", "hey", "namaste", "नमस्ते", "నమస్తే", "హలో", "हैलो"}:
        return "greeting", {}
    return "unknown", {}

def _slots(intent: str, text: str) -> dict:
    if intent == "transfer":
        acct = re.search(r"\bBV\d{3,}\b", text, re.I)
        acct_s = acct.group(0).upper() if acct else None
        nums = [n for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text) if not (acct_s and n in acct_s)]
        amount = None
        for n in nums:
            n2 = n.replace(",", "")
            if len(n2.split(".")[0]) <= 8:
                amount = float(n2); break
        return {"amount": amount, "to_account": acct_s}
    if intent == "service_request":
        t = text.lower()
        rtype = "CARD_BLOCK" if "block" in t or "ब्लॉक" in t or "బ్లాక్" in t else "CHEQUE_BOOK" if "cheque" in t or "చెక్" in t else "GENERAL_COMPLAINT"
        return {"request_type": rtype, "details": redact(text)[:300]}
    if intent == "emi_schedule":
        m = re.search(r"\b(\d{1,2})\s*(?:month|mahine|महीने|నెలల)", text.lower())
        return {"months": int(m.group(1)) if m else 3}
    return {}

_YES = {"yes", "yeah", "yep", "ok", "okay", "sure", "confirm", "haan", "han", "ha", "haa", "हाँ", "हां", "जी", "ठीक", "सही",
        "avunu", "avnu", "sare", "అవును", "సరే", "ఔను"}
_NO = {"no", "nope", "cancel", "stop", "nahi", "nahin", "na", "नहीं", "नही", "रुको", "kaadu", "kadu", "వద్దు", "కాదు", "లేదు"}

def yes_no(text: str) -> str | None:
    toks = {w.strip(".,!?।") for w in text.lower().split()}
    y, n = bool(toks & _YES), bool(toks & _NO)
    if y and not n: return "yes"
    if n and not y: return "no"
    return None
