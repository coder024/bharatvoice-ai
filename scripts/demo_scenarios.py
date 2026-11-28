"""Runs the three required failure demos + a happy path against a running stack (docker compose up).
Usage: python scripts/demo_scenarios.py [http://localhost:8000]   (needs: pip install httpx)"""
import sys, httpx

AI = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
BANK = "http://localhost:8080"

def call(phone, turns):
    c = httpx.Client(base_url=AI, timeout=15)
    sid = c.post("/v1/calls", json={"phone": phone}).json()["session_id"]
    for t in turns:
        text, conf = (t, 1.0) if isinstance(t, str) else t
        r = c.post(f"/v1/calls/{sid}/text", json={"text": text, "asr_confidence": conf}).json()
        shown = "[PIN]" if text.strip().isdigit() else text
        print(f"  customer: {shown}\n  agent   : {r['reply_text']}   <{r['intent']}, handoff={r['handoff']}>")

print("\n=== 0. Happy path (Hinglish) ===")
call("9000000001", ["Hi, mera last transaction kya tha?", "1234", "mera EMI kab hai?"])

print("\n=== 1. AI misunderstands the customer ===")
call("9000000001", [("blah mumble", 0.2), ("uh", 0.3)])
call("9000000001", ["what is the weather on mars", "tell me about the moon"])

print("\n=== 2. Unauthorized operation ===")
call("9000000001", ["transfer 90000 to BV0002", "1234", "yes"])           # over voice limit -> step-up -> human
tok = httpx.post(f"{BANK}/api/auth/pin", json={"phone": "9000000002", "pin": "4321"}).json()["token"]
r = httpx.get(f"{BANK}/api/v1/accounts/BV0001/balance", headers={"Authorization": f"Bearer {tok}"})
print(f"  Lakshmi's token reading Ravi's account BV0001 -> HTTP {r.status_code} {r.json().get('code')}")
print(f"  No token at all -> HTTP {httpx.get(f'{BANK}/api/v1/accounts').status_code}")

print("\n=== 3. Bank API failure ===")
print("  Run:  docker compose stop backend   then re-run this block; expect 'api_error' then a handoff on the 2nd failure.")
call("9000000001", ["balance", "1234", "balance", "balance"])
