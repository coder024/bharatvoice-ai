"""Prometheus metrics with a no-op fallback so unit tests need no extra deps."""
try:
    from prometheus_client import Counter, Histogram
    TURN_LATENCY = Histogram("bv_turn_latency_seconds", "End-to-end turn latency", ["stage"],
                             buckets=(.1, .25, .5, 1, 1.5, 2, 3, 5, 8))
    TASKS = Counter("bv_tasks_total", "Task outcomes", ["intent", "outcome"])
    BANK_CALLS = Counter("bv_bank_api_calls_total", "Bank API calls", ["status"])
    HANDOFFS = Counter("bv_handoffs_total", "Human handoffs", ["reason"])
    def observe(stage: str, seconds: float): TURN_LATENCY.labels(stage).observe(seconds)
    def task(intent: str, outcome: str): TASKS.labels(intent, outcome).inc()
    def bank_call(status: str): BANK_CALLS.labels(status).inc()
    def handoff(reason: str): HANDOFFS.labels(reason).inc()
except ImportError:  # pragma: no cover
    def observe(*a, **k): pass
    def task(*a, **k): pass
    def bank_call(*a, **k): pass
    def handoff(*a, **k): pass
