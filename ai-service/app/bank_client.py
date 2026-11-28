"""HTTP client for the Spring Boot banking API: timeouts, bounded retries, and a circuit breaker."""
import asyncio, time
import httpx
from . import config, metrics
from .errors import BankApiError

class CircuitBreaker:
    def __init__(self, threshold: int = 5, reset_s: float = 20):
        self.threshold, self.reset_s, self.failures, self.opened_at = threshold, reset_s, 0, 0.0
    def allow(self) -> bool:
        return self.failures < self.threshold or (time.monotonic() - self.opened_at) > self.reset_s  # half-open after reset_s
    def record(self, ok: bool):
        if ok: self.failures = 0
        else:
            self.failures += 1
            if self.failures >= self.threshold: self.opened_at = time.monotonic()

class BankClient:
    def __init__(self, http: httpx.AsyncClient | None = None):
        self.http = http or httpx.AsyncClient(base_url=config.BANK_API_URL, timeout=config.BANK_TIMEOUT_S)
        self.breaker = CircuitBreaker()

    async def _call(self, method: str, path: str, token: str | None = None, *, json=None, headers=None, params=None, retries: int = 0):
        if not self.breaker.allow():
            metrics.bank_call("circuit_open"); raise BankApiError(503, "CIRCUIT_OPEN", "bank API temporarily disabled")
        h = dict(headers or {})
        if token: h["Authorization"] = f"Bearer {token}"
        last: BankApiError | None = None
        for attempt in range(retries + 1):
            try:
                r = await self.http.request(method, path, json=json, headers=h, params=params)
            except httpx.HTTPError as e:
                last = BankApiError(503, "BANK_UNAVAILABLE", type(e).__name__)
            else:
                if r.status_code < 400:
                    self.breaker.record(True); metrics.bank_call("ok"); return r.json()
                body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
                last = BankApiError(r.status_code, body.get("code", "ERROR"), body.get("message", ""))
                if r.status_code < 500:               # 4xx = business answer, not an outage: never retry, never trip the breaker
                    self.breaker.record(True); metrics.bank_call(str(r.status_code)); raise last
            self.breaker.record(False); metrics.bank_call("error")
            if attempt < retries: await asyncio.sleep(0.2 * 2 ** attempt)
        raise last  # type: ignore[misc]

    async def verify_pin(self, phone: str, pin: str) -> dict:
        return await self._call("POST", "/api/auth/pin", json={"phone": phone, "pin": pin})
    async def balance(self, token: str, acct: str) -> dict:
        return await self._call("GET", f"/api/v1/accounts/{acct}/balance", token, retries=2)
    async def last_transactions(self, token: str, acct: str, limit: int = 1) -> list:
        return await self._call("GET", f"/api/v1/accounts/{acct}/transactions", token, params={"limit": limit}, retries=2)
    async def loan_info(self, token: str) -> dict:
        return await self._call("GET", "/api/v1/loans", token, retries=2)
    async def emi_schedule(self, token: str, months: int = 3) -> list:
        return await self._call("GET", "/api/v1/loans/emi-schedule", token, params={"months": months}, retries=2)
    async def raise_request(self, token: str, rtype: str, details: str) -> dict:
        return await self._call("POST", "/api/v1/service-requests", token, json={"type": rtype, "details": details})
    async def transfer(self, token: str, acct: str, to: str, amount: float, idem_key: str) -> dict:
        # Safe to retry: the Idempotency-Key makes the backend return the original result instead of debiting twice.
        return await self._call("POST", f"/api/v1/accounts/{acct}/transfers", token, json={"toAccount": to, "amount": amount, "remark": "Voice transfer"},
                                headers={"Idempotency-Key": idem_key}, retries=2)
