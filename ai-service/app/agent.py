"""Conversation orchestrator: NLU -> auth gate -> tool call -> grounded reply, with safety rails.

Design rules (see docs/interview-notes.md):
  * The LLM only picks an intent + slots and phrases a reply. It never calls the bank directly and never sees PINs.
  * Anything that moves money needs an explicit yes/no confirmation handled by code, not by the LLM.
  * Every failure path ends in a defined state: clarify, retry, fallback template, or human handoff.
"""
import json, re, time, uuid
from dataclasses import dataclass, asdict
from . import events, metrics, nlu
from .errors import BankApiError
from .memory import Session, SessionStore
from .templates import LANG_NAMES, say

AUTH_REQUIRED = {"last_transaction", "balance", "emi_schedule", "loan_info", "payment_reminder", "service_request", "transfer"}

@dataclass
class TurnResult:
    reply_text: str
    intent: str
    language: str
    state: str
    handoff: bool = False
    tool_status: str = "none"     # none | ok | error
    latency_ms: int = 0
    nlu_source: str = "rules"     # rules | llm | rules_fallback

    def to_dict(self): return asdict(self)

def fmt(x) -> str: return f"{float(x):,.2f}"

def numbers_grounded(reply: str, data: dict) -> bool:
    """Reject LLM replies that contain a number not present in the tool result (anti-hallucination guard)."""
    blob = json.dumps(data, ensure_ascii=False).replace(",", "")
    for n in re.findall(r"\d[\d,]*\.?\d*", reply):
        n = n.replace(",", "").rstrip(".")
        if n and n not in blob and n.rstrip("0").rstrip(".") not in blob: return False
    return True

CLASSIFY_PROMPT = (
    "You classify requests to a bank voice assistant. The customer speaks Hindi, English, Telugu or a mix "
    "(Hinglish/Tenglish, may be romanised). Reply with ONLY JSON, no prose: "
    '{"intent": one of %s, "slots": {"amount": number|null, "to_account": string|null, "months": int|null, '
    '"request_type": string|null, "details": string|null}, "confidence": 0..1}. '
    "Use 'unknown' if unsure. Never invent amounts or account numbers.")

class Agent:
    def __init__(self, bank, store: SessionStore, llm=None, asr_min_conf: float = 0.55):
        self.bank, self.store, self.llm, self.asr_min_conf = bank, store, llm, asr_min_conf

    async def start(self, phone: str) -> tuple[str, str]:
        s = await self.store.create(phone)
        events.publish("call_started", sid=s.id)
        return s.id, say(s.lang, "greeting")

    # ------------------------------------------------------------------ main entry
    async def handle_turn(self, sid: str, text: str, asr_conf: float = 1.0, stt_lang: str | None = None) -> TurnResult:
        t0 = time.perf_counter()
        async with self.store.lock(sid):
            s = await self.store.get(sid)
            if s is None: raise KeyError("unknown or expired session")
            if s.state == "handed_off":
                r = TurnResult(say(s.lang, "handoff"), "human_handoff", s.lang, s.state, handoff=True)
            else:
                lang = nlu.detect_language(text, stt_lang)
                if lang: s.lang = lang
                r = await self._turn(s, text, asr_conf)
            r.latency_ms = int((time.perf_counter() - t0) * 1000)
            s.history = (s.history + [{"role": "bot", "text": nlu.redact(r.reply_text)}])[-12:]
            await self.store.save(s)
        metrics.observe("agent", r.latency_ms / 1000)
        events.publish("turn", sid=sid, user=nlu.redact(text), reply=r.reply_text, intent=r.intent, lang=r.language,
                       state=r.state, handoff=r.handoff, tool_status=r.tool_status, latency_ms=r.latency_ms)
        return r

    def _res(self, s: Session, key: str, intent: str, **kw) -> TurnResult:
        return TurnResult(say(s.lang, key, **kw), intent, s.lang, s.state, tool_status=kw.pop("_ts", "none"))

    async def _turn(self, s: Session, text: str, asr_conf: float) -> TurnResult:
        in_pin = s.state == "awaiting_pin"
        s.history = (s.history + [{"role": "user", "text": "[PIN]" if in_pin else nlu.redact(text)}])[-12:]

        # 1) Speech recognition looks unreliable -> ask again; two misses in a row -> human.
        if not text.strip() or asr_conf < self.asr_min_conf:
            s.misses += 1
            metrics.task("asr_low_confidence", "clarify")
            if s.misses >= 2: return self._handoff(s, "asr_failures")
            return self._res(s, "clarify", "clarify")
        s.misses = 0

        if in_pin: return await self._pin_step(s, text)
        if s.pending: return await self._confirm_step(s, text)

        intent, slots, src = await self._classify(s, text)
        s.unknowns = s.unknowns + 1 if intent == "unknown" else 0
        if intent == "unknown":
            metrics.task("unknown", "misunderstood")
            if s.unknowns >= 2: return self._handoff(s, "not_understood")
            return self._res(s, "unknown", intent)
        if intent == "greeting": return self._res(s, "greeting", intent)
        if intent == "human_handoff": return self._handoff(s, "customer_request")

        s.last_intent = intent
        if intent in AUTH_REQUIRED and not s.token:       # authentication gate
            s.state, s.resume_intent, s.resume_slots = "awaiting_pin", intent, slots
            r = self._res(s, "ask_pin", intent); r.nlu_source = src; return r
        r = await self._execute(s, intent, slots)
        r.nlu_source = src
        return r

    # ------------------------------------------------------------------ NLU
    async def _classify(self, s: Session, text: str) -> tuple[str, dict, str]:
        if self.llm is None:
            i, sl = nlu.classify_rules(text); return i, sl, "rules"
        try:
            ctx = "\n".join(f"{h['role']}: {h['text']}" for h in s.history[-4:])
            raw = await self.llm.chat([{"role": "system", "content": CLASSIFY_PROMPT % nlu.INTENTS},
                                       {"role": "user", "content": f"Recent turns:\n{ctx}\n\nCustomer said: {nlu.redact(text)}"}])
            raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.S)
            j = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
            intent = j.get("intent", "unknown")
            if intent not in nlu.INTENTS or float(j.get("confidence", 1)) < 0.5: intent = "unknown"
            slots = {k: v for k, v in (j.get("slots") or {}).items() if v is not None}
            if intent == "unknown":                      # second opinion from rules avoids pointless re-asks
                ri, rs = nlu.classify_rules(text)
                if ri != "unknown": return ri, rs, "rules_fallback"
            return intent, slots, "llm"
        except Exception:                                # LLM down / bad JSON -> deterministic fallback
            i, sl = nlu.classify_rules(text); return i, sl, "rules_fallback"

    # ------------------------------------------------------------------ steps
    async def _pin_step(self, s: Session, text: str) -> TurnResult:
        digits = "".join(re.findall(r"\d", text))
        if len(digits) != 4: return self._res(s, "ask_pin", "authenticate")
        try:
            auth = await self.bank.verify_pin(s.phone, digits)
        except BankApiError as e:
            if e.status == 423: return self._handoff(s, "account_locked", key="locked")
            if e.status == 401:
                s.pin_fails += 1
                if s.pin_fails >= 3: return self._handoff(s, "pin_failures", key="locked")
                return self._res(s, "pin_fail", "authenticate")
            return self._bank_error(s, e, "authenticate")
        s.token, s.customer_name, s.state, s.pin_fails = auth["token"], auth["customerName"], "active", 0
        s.primary_account = auth["accounts"][0]["accountNumber"] if auth["accounts"] else None
        events.publish("authenticated", sid=s.id)
        intent, slots, s.resume_intent, s.resume_slots = s.resume_intent, s.resume_slots, None, {}
        ok = say(s.lang, "pin_ok", name=s.customer_name or "")
        if not intent: return TurnResult(ok, "authenticate", s.lang, s.state)
        r = await self._execute(s, intent, slots)
        r.reply_text = f"{ok} {r.reply_text}"
        return r

    async def _confirm_step(self, s: Session, text: str) -> TurnResult:
        yn = nlu.yes_no(text)
        p = s.pending
        if yn is None:
            return self._res(s, "confirm", "transfer", amount=fmt(p["amount"]), last4=p["to"][-4:])
        s.pending = None
        if yn == "no":
            metrics.task("transfer", "cancelled"); return self._res(s, "cancelled", "transfer")
        try:
            d = await self.bank.transfer(s.token, s.primary_account, p["to"], p["amount"], p["idem_key"])
            s.api_fails = 0; metrics.task("transfer", "completed")
            return self._res(s, "done", "transfer", balance=fmt(d["balanceAfter"]), _ts="ok")
        except BankApiError as e:
            return self._bank_error(s, e, "transfer")

    async def _execute(self, s: Session, intent: str, slots: dict) -> TurnResult:
        acct = s.primary_account
        try:
            if intent == "balance":
                d = await self.bank.balance(s.token, acct)
                return await self._ok(s, intent, "balance", d, amount=fmt(d["balance"]))
            if intent == "last_transaction":
                rows = await self.bank.last_transactions(s.token, acct, 1)
                if not rows: return await self._ok(s, intent, "no_txn", {})
                t = rows[0]
                return await self._ok(s, intent, "last_txn", t, amount=fmt(t["amount"]), kind=say(s.lang, t["type"]),
                                      date=str(t["createdAt"])[:10], desc=t.get("description") or "")
            if intent in ("emi_schedule", "payment_reminder", "loan_info"):
                loan = await self.bank.loan_info(s.token)
                if intent == "loan_info":
                    return await self._ok(s, intent, "loan", loan, outstanding=fmt(loan["outstanding"]), rate=loan["annualRatePct"])
                if intent == "payment_reminder":
                    return await self._ok(s, intent, "reminder", loan, emi=fmt(loan["emiAmount"]), due=loan["nextDueDate"])
                return await self._ok(s, intent, "emi", loan, emi=fmt(loan["emiAmount"]), due=loan["nextDueDate"])
            if intent == "service_request":
                d = await self.bank.raise_request(s.token, slots.get("request_type", "GENERAL_COMPLAINT"), slots.get("details", ""))
                return await self._ok(s, intent, "sr", d, ref=d["reference"])
            if intent == "transfer":
                amt, to = slots.get("amount"), slots.get("to_account")
                if not amt or not to: return self._res(s, "need_slots", intent)
                s.pending = {"amount": float(amt), "to": str(to), "idem_key": uuid.uuid4().hex}
                return self._res(s, "confirm", intent, amount=fmt(amt), last4=str(to)[-4:])
        except BankApiError as e:
            return self._bank_error(s, e, intent)
        return self._res(s, "unknown", "unknown")

    async def _ok(self, s: Session, intent: str, key: str, data, **kw) -> TurnResult:
        s.api_fails = 0
        metrics.task(intent, "completed")
        text = say(s.lang, key, **kw)                       # grounded template is always available
        if self.llm is not None and key not in ("no_txn",) and isinstance(data, dict) and data:
            try:
                out = await self.llm.chat([
                    {"role": "system", "content": f"You are a polite bank voice assistant. Reply ONLY in {LANG_NAMES[s.lang]}. "
                     "Use ONLY the facts in DATA. At most two short sentences, plain text, no markdown, no emojis."},
                    {"role": "user", "content": f"DATA: {json.dumps(data, ensure_ascii=False)}\nReference answer: {text}"}], max_tokens=150)
                out = re.sub(r"<think>.*?</think>", "", out, flags=re.S).strip()
                if out and numbers_grounded(out, data | {k: v for k, v in kw.items()}): text = out
            except Exception: pass
        return TurnResult(text, intent, s.lang, s.state, tool_status="ok")

    def _bank_error(self, s: Session, e: BankApiError, intent: str) -> TurnResult:
        events.publish("bank_error", sid=s.id, status=e.status, code=e.code, intent=intent)
        if e.code == "STEP_UP_REQUIRED":
            metrics.task(intent, "step_up"); return self._handoff(s, "step_up_required", key="step_up")
        if e.status == 403:
            metrics.task(intent, "forbidden"); r = self._res(s, "forbidden", intent); r.tool_status = "error"; return r
        if e.status == 401:                                   # token expired -> re-authenticate, then resume
            s.token, s.state, s.resume_intent = None, "awaiting_pin", intent
            return self._res(s, "expired", intent)
        if e.code == "INSUFFICIENT_FUNDS": return self._res(s, "insufficient", intent)
        if e.code == "NO_LOAN": return self._res(s, "no_loan", intent)
        s.api_fails += 1                                      # 5xx / timeout / circuit open
        metrics.task(intent, "api_failure")
        if s.api_fails >= 2: return self._handoff(s, "api_failures")
        r = self._res(s, "api_error", intent); r.tool_status = "error"; return r

    def _handoff(self, s: Session, reason: str, key: str = "handoff") -> TurnResult:
        s.state = "handed_off"; s.pending = None
        metrics.handoff(reason)
        events.publish("handoff", sid=s.id, reason=reason, summary=s.history[-6:], phone_tail=s.phone[-4:])
        return TurnResult(say(s.lang, key), "human_handoff", s.lang, s.state, handoff=True)
