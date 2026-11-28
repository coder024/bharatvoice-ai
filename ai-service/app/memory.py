"""Conversation memory. Redis in production (shared across replicas, TTL), in-memory dict for dev/tests."""
import asyncio, contextlib, json, uuid
from dataclasses import dataclass, field, asdict

@dataclass
class Session:
    id: str
    phone: str
    lang: str = "en"
    state: str = "active"            # active | awaiting_pin | handed_off
    token: str | None = None          # short-lived bank JWT (TTL-bound in Redis)
    customer_name: str | None = None
    primary_account: str | None = None
    pending: dict | None = None       # money-moving action waiting for an explicit yes/no
    resume_intent: str | None = None
    resume_slots: dict = field(default_factory=dict)
    misses: int = 0                   # consecutive low-confidence ASR turns
    unknowns: int = 0                 # consecutive 'did not understand' turns
    pin_fails: int = 0
    api_fails: int = 0
    last_intent: str | None = None
    history: list = field(default_factory=list)   # [{"role": "user"|"bot", "text": redacted}]

class SessionStore:
    def __init__(self, redis_url: str = "", ttl: int = 1800):
        self.ttl = ttl
        self._mem: dict[str, str] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self.r = None
        if redis_url:
            import redis.asyncio as aioredis
            self.r = aioredis.from_url(redis_url, decode_responses=True)

    async def create(self, phone: str) -> Session:
        s = Session(id=uuid.uuid4().hex, phone=phone); await self.save(s); return s

    async def get(self, sid: str) -> Session | None:
        raw = await self.r.get(f"sess:{sid}") if self.r else self._mem.get(sid)
        return Session(**json.loads(raw)) if raw else None

    async def save(self, s: Session):
        raw = json.dumps(asdict(s), ensure_ascii=False)
        if self.r: await self.r.set(f"sess:{s.id}", raw, ex=self.ttl)
        else: self._mem[s.id] = raw

    @contextlib.asynccontextmanager
    async def lock(self, sid: str):
        """Serialise turns of ONE call (barge-in / double submits) while different calls run in parallel."""
        if self.r:
            async with self.r.lock(f"lock:{sid}", timeout=30, blocking_timeout=5): yield
        else:
            lk = self._locks.setdefault(sid, asyncio.Lock())
            async with lk: yield
