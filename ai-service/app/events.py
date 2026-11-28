"""Fan-out of conversation events to the live dashboard (SSE) and, optionally, Kafka."""
import asyncio, json, logging, time

log = logging.getLogger("events")
_subs: set[asyncio.Queue] = set()
_kafka = None  # AIOKafkaProducer once started

def subscribe() -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue(maxsize=200); _subs.add(q); return q

def unsubscribe(q: asyncio.Queue): _subs.discard(q)

def publish(kind: str, **data):
    ev = {"kind": kind, "ts": time.time(), **data}
    for q in list(_subs):
        try: q.put_nowait(ev)
        except asyncio.QueueFull: pass
    if _kafka is not None:
        try: asyncio.get_running_loop().create_task(_send(ev))
        except RuntimeError: pass

async def _send(ev: dict):
    try: await _kafka.send_and_wait("bv.conversation.events", json.dumps(ev, ensure_ascii=False).encode(), key=str(ev.get("sid", "")).encode())
    except Exception as e: log.warning("kafka publish failed: %s", e)

async def start_kafka(bootstrap: str):
    global _kafka
    if not bootstrap: return
    try:
        from aiokafka import AIOKafkaProducer
        p = AIOKafkaProducer(bootstrap_servers=bootstrap, request_timeout_ms=2000)
        await asyncio.wait_for(p.start(), 4); _kafka = p
    except Exception as e:
        log.warning("Kafka unavailable, continuing without it: %s", e)

async def stop_kafka():
    if _kafka is not None: await _kafka.stop()
