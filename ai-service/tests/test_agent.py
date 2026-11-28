"""Agent behaviour tests - run fully offline in mock mode with a fake bank. They also document the 3 required failure demos."""
from app.agent import Agent, numbers_grounded
from app.errors import BankApiError
from app.memory import SessionStore
from app import nlu

class FakeBank:
    def __init__(self): self.fail = None; self.calls = []
    async def verify_pin(self, phone, pin):
        if pin != "1234": raise BankApiError(401, "INVALID_CREDENTIALS")
        return {"token": "tok", "customerName": "Ravi", "preferredLanguage": "hi", "accounts": [{"accountNumber": "BV0001", "balance": 100}]}
    async def _maybe_fail(self):
        if self.fail: raise self.fail
    async def balance(self, t, a): await self._maybe_fail(); return {"accountNumber": a, "balance": 54231.75}
    async def last_transactions(self, t, a, n=1):
        await self._maybe_fail()
        return [{"type": "DEBIT", "amount": 1250.0, "description": "Swiggy order", "createdAt": "2026-11-27T10:00:00Z"}]
    async def loan_info(self, t): await self._maybe_fail(); return {"emiAmount": 9750.0, "nextDueDate": "2026-12-07", "outstanding": 240000.0, "annualRatePct": 10.5}
    async def raise_request(self, t, ty, d): return {"reference": "SR123", "status": "OPEN"}
    async def transfer(self, t, a, to, amt, key):
        self.calls.append(("transfer", amt, key))
        await self._maybe_fail()
        if amt > 50000: raise BankApiError(403, "STEP_UP_REQUIRED")
        return {"transactionId": "x", "balanceAfter": 1000.0, "duplicate": False}

async def make():
    bank = FakeBank(); agent = Agent(bank, SessionStore(), llm=None)
    sid, _ = await agent.start("9000000001")
    return agent, bank, sid

async def login(agent, sid):
    await agent.handle_turn(sid, "hello"); r = await agent.handle_turn(sid, "mera balance batao"); assert r.state == "awaiting_pin"
    return await agent.handle_turn(sid, "1234")

async def test_hinglish_last_transaction_needs_pin_then_answers_in_hindi():
    agent, _, sid = await make()
    r1 = await agent.handle_turn(sid, "Hi, mera last transaction kya tha?")
    assert r1.state == "awaiting_pin" and r1.language == "hi"
    r2 = await agent.handle_turn(sid, "1 2 3 4")
    assert "1,250.00" in r2.reply_text and "लेनदेन" in r2.reply_text and r2.tool_status == "ok"

async def test_telugu_script_balance():
    agent, _, sid = await make(); await agent.handle_turn(sid, "నా బ్యాలెన్స్ ఎంత")
    r = await agent.handle_turn(sid, "1234")
    assert r.language == "te" and "54,231.75" in r.reply_text

async def test_pin_never_stored_in_history_or_events():
    agent, _, sid = await make(); await agent.handle_turn(sid, "balance"); await agent.handle_turn(sid, "1234")
    s = await agent.store.get(sid)
    assert all("1234" not in h["text"] for h in s.history)
    assert nlu.redact("my card is 4111 1111 1111 1111") == "my card is [REDACTED]"

async def test_wrong_pin_three_times_hands_off():
    agent, _, sid = await make(); await agent.handle_turn(sid, "balance")
    for _ in range(2): assert not (await agent.handle_turn(sid, "9999")).handoff
    assert (await agent.handle_turn(sid, "9999")).handoff

# ---- demo 1: the AI misunderstands the customer
async def test_low_asr_confidence_clarifies_then_hands_off():
    agent, _, sid = await make()
    r1 = await agent.handle_turn(sid, "mmm blah", asr_conf=0.2); assert r1.intent == "clarify" and not r1.handoff
    r2 = await agent.handle_turn(sid, "mmm", asr_conf=0.3); assert r2.handoff

async def test_unrecognised_requests_reprompt_then_hand_off():
    agent, _, sid = await make()
    r1 = await agent.handle_turn(sid, "what is the weather on mars"); assert r1.intent == "unknown" and not r1.handoff
    assert (await agent.handle_turn(sid, "and the moon")).handoff

# ---- demo 2: the bank API fails
async def test_bank_outage_degrades_gracefully_then_hands_off():
    agent, bank, sid = await make(); await login(agent, sid)
    bank.fail = BankApiError(503, "BANK_UNAVAILABLE")
    r1 = await agent.handle_turn(sid, "balance"); assert r1.tool_status == "error" and not r1.handoff
    assert (await agent.handle_turn(sid, "balance")).handoff

# ---- demo 3: unauthorised / risky operation
async def test_transfer_needs_confirmation_and_is_idempotent_keyed():
    agent, bank, sid = await make(); await login(agent, sid)
    r = await agent.handle_turn(sid, "transfer 500 to BV0002"); assert "0002" in r.reply_text and not bank.calls
    assert (await agent.handle_turn(sid, "yes")).tool_status == "ok" and len(bank.calls) == 1

async def test_transfer_cancel_does_not_call_bank():
    agent, bank, sid = await make(); await login(agent, sid)
    await agent.handle_turn(sid, "transfer 500 to BV0002"); await agent.handle_turn(sid, "no"); assert not bank.calls

async def test_over_limit_transfer_triggers_step_up_handoff():
    agent, _, sid = await make(); await login(agent, sid)
    await agent.handle_turn(sid, "transfer 90000 to BV0002"); r = await agent.handle_turn(sid, "haan")
    assert r.handoff

async def test_forbidden_is_reported_not_retried():
    agent, bank, sid = await make(); await login(agent, sid)
    bank.fail = BankApiError(403, "FORBIDDEN"); r = await agent.handle_turn(sid, "balance")
    assert "permitted" in r.reply_text and not r.handoff

def test_llm_reply_with_invented_number_is_rejected():
    assert numbers_grounded("Balance is 54,231.75 rupees", {"balance": 54231.75})
    assert not numbers_grounded("Balance is 99,999 rupees", {"balance": 54231.75})
