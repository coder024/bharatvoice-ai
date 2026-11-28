"""Concurrent-call load test. Prints p50/p95 latency, task completion and failure rate.
Usage: python scripts/load_test.py --calls 50 --concurrency 10"""
import argparse, asyncio, statistics, time
import httpx

async def one_call(c: httpx.AsyncClient, i: int, lat: list, stats: dict):
    phone = "9000000001" if i % 2 == 0 else "9000000002"
    pin = "1234" if i % 2 == 0 else "4321"
    sid = (await c.post("/v1/calls", json={"phone": phone})).json()["session_id"]
    for text in ["mera balance kitna hai", pin, "last transaction batao"]:
        t0 = time.perf_counter()
        try:
            r = await c.post(f"/v1/calls/{sid}/text", json={"text": text})
            lat.append((time.perf_counter() - t0) * 1000)
            j = r.json(); stats["turns"] += 1
            if j["tool_status"] == "ok": stats["ok"] += 1
            elif j["tool_status"] == "error" or j["handoff"]: stats["failed"] += 1
        except Exception:
            stats["http_errors"] += 1

async def main(n: int, conc: int, url: str):
    lat, stats, sem = [], {"turns": 0, "ok": 0, "failed": 0, "http_errors": 0}, asyncio.Semaphore(conc)
    async with httpx.AsyncClient(base_url=url, timeout=20) as c:
        async def guarded(i):
            async with sem: await one_call(c, i, lat, stats)
        t0 = time.perf_counter(); await asyncio.gather(*(guarded(i) for i in range(n))); dur = time.perf_counter() - t0
    lat.sort()
    print(f"calls={n} concurrency={conc} duration={dur:.1f}s turns={stats['turns']}")
    print(f"latency ms  p50={statistics.median(lat):.0f}  p95={lat[int(len(lat)*0.95)-1]:.0f}  max={lat[-1]:.0f}")
    print(f"tool success={stats['ok']}  tool/handoff failures={stats['failed']}  http errors={stats['http_errors']}")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--calls", type=int, default=50)
    ap.add_argument("--concurrency", type=int, default=10); ap.add_argument("--url", default="http://localhost:8000")
    a = ap.parse_args(); asyncio.run(main(a.calls, a.concurrency, a.url))
