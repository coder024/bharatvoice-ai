# Interview discussion notes

## Latency
Budget ≈ STT 400–800 ms + NLU 300–600 ms + bank 50–150 ms + TTS 300–700 ms (measure yours — see `timings_ms` in `/audio` responses and the `bv_turn_latency_seconds{stage}` histogram).
Levers used/available: async I/O end-to-end; rule-based fast path when the LLM is slow (6 s timeout → deterministic fallback); templated replies skip an LLM call; 2.5 s bank timeout; stream TTS and play first sentence early; keep one pooled `httpx` client; regional deployment (ap-south-1) near Sarvam/users; cache read-only data (EMI schedule) in Redis with short TTL.

## Incorrect speech recognition
Confidence gate (`ASR_MIN_CONF`) → re-ask; two misses → human. Never act on money-moving entities blindly: amount and last four digits of the destination are **read back and need yes/no** (handled in code, not the LLM). LLM sees only redacted text. Code-mixed input is handled by auto language detection plus a rules fallback with romanised Hindi/Telugu keywords. Log (redacted) transcripts to build a WER test set.

## Duplicate transactions
Client sends `Idempotency-Key` (uuid generated once per confirmed intent). Backend has a unique constraint `(account_id, idempotency_key)`; replays return the original result with `duplicate=true`. Retries after timeouts are therefore safe. `@Version` optimistic locking stops two concurrent debits from overdrawing; the loser gets 409 and can retry.

## Authentication & authorization
PIN → bcrypt check → short-lived JWT (20 min); 3 failures → 15 min lock + audit + human. Authorization is by ownership: account numbers in the URL are checked against the JWT subject (403 + audit on mismatch). Voice channel transfer limit with `STEP_UP_REQUIRED` for larger amounts. PINs are never stored, logged, sent to the LLM or published to Kafka (regex redaction). Production: DTMF/OTP, speaker verification, device binding.

## API failures
Timeouts + bounded retries with exponential backoff (only for idempotent calls), circuit breaker (5 failures → open 20 s), 4xx treated as business answers not outages, graceful apology, second failure → human handoff, `bank_error` events on the dashboard, `bv_bank_api_calls_total` for alerting.

## Concurrent calls
AI service is stateless; session state in Redis (TTL 30 min) so any replica can serve any turn; per-call Redis lock serialises barge-in/double-submit turns of the *same* call; different calls run in parallel on the async event loop. Backend is stateless behind a load balancer; Postgres row versioning protects balances. Scale on CPU/latency with ECS Fargate autoscaling; Kafka decouples audit/analytics from the hot path.

## Interruptions / follow-ups
Client does voice-activity detection and stops playback on barge-in, then sends the new utterance; the call lock guarantees ordering. Conversation history (last 12 redacted turns) is given to the LLM classifier so follow-ups like "and the one before that?" can be resolved.

## Human handoff
Triggered by: customer request, repeated ASR failure, repeated misunderstanding, step-up required, locked account, repeated API failure. A `handoff` event carries a redacted summary of the last turns for the agent desktop.
