# BharatVoice AI 🇮🇳🎙️

A multilingual (Hindi · English · Telugu) **voice banking agent**. A customer calls, speaks naturally (even Hinglish: *"Hi, mera last transaction kya tha?"*), and the agent authenticates them, calls a mock core-banking API through tools, and answers back in speech.

![CI](https://github.com/<your-username>/bharatvoice-ai/actions/workflows/ci.yml/badge.svg)

## Architecture

```mermaid
flowchart LR
  C[Caller / Web client] -->|audio| AI[FastAPI<br/>AI orchestrator]
  AI -->|STT| S1[Sarvam STT]
  AI -->|intent + reply| S2[Sarvam LLM]
  AI -->|TTS| S3[Sarvam Bulbul]
  AI <-->|session memory, locks| R[(Redis)]
  AI -->|REST + JWT + Idempotency-Key| B[Spring Boot<br/>Mock Banking API]
  B --> P[(PostgreSQL)]
  B -->|audit events| K{{Kafka}}
  AI -->|conversation events| K
  AI -->|SSE| D[Live dashboard]
  AI -.->|/metrics| M[Prometheus]
```

### One turn

```mermaid
sequenceDiagram
  participant U as Customer
  participant A as AI service
  participant L as Sarvam
  participant B as Bank API
  U->>A: audio
  A->>L: STT (language auto-detected)
  A->>A: low confidence? -> clarify / handoff
  A->>L: classify intent (rules fallback)
  alt not authenticated
    A->>U: "Please tell me your PIN"
    U->>A: PIN (redacted everywhere)
    A->>B: POST /api/auth/pin -> JWT
  end
  A->>B: tool call (JWT, retries, circuit breaker)
  A->>L: phrase reply (numbers verified against tool data)
  A->>L: TTS
  A->>U: audio
```

## Quick start (macOS)

```bash
git clone https://github.com/<your-username>/bharatvoice-ai && cd bharatvoice-ai
cp .env.example .env              # SARVAM_MOCK=true works with no API key
docker compose up --build
```

| What | URL |
|---|---|
| Live dashboard + call simulator | http://localhost:8000/dashboard/ |
| Swagger (bank API) | http://localhost:8080/swagger-ui/index.html |
| AI service docs | http://localhost:8000/docs |
| Metrics | http://localhost:8000/metrics · http://localhost:8080/actuator/prometheus |

Demo users: **Ravi** `9000000001` PIN `1234` (Hindi) · **Lakshmi** `9000000002` PIN `4321` (Telugu).
Real speech: set `SARVAM_MOCK=false` and `SARVAM_API_KEY` in `.env`.

```bash
pip install httpx
python scripts/demo_scenarios.py     # happy path + the 3 failure demos
python scripts/load_test.py --calls 50 --concurrency 10
```

## Capabilities
Balance · last transactions · EMI schedule · loan questions · payment reminders · service requests · confirmed fund transfer · human handoff — in Hindi, English, Telugu, with conversation memory and live event stream.

## Failure demos
| Scenario | Behaviour | Test |
|---|---|---|
| AI misunderstands | Low ASR confidence → "say that again" → 2nd miss → human. Unknown intent twice → human. | `test_low_asr_confidence_*`, `test_unrecognised_*` |
| API failure | Timeout/5xx → retry w/ backoff → polite apology → 2nd failure → human. Circuit breaker stops hammering a dead backend. | `test_bank_outage_*` |
| Unauthorized | No JWT → 401. Other customer's account → 403 + audit row. Amount over voice limit → `STEP_UP_REQUIRED` → human. 3 bad PINs → lock + human. | `test_over_limit_*`, `BankingServiceTest` |

Sample conversations: [docs/conversations.md](docs/conversations.md) · Design Q&A: [docs/interview-notes.md](docs/interview-notes.md)

## Tests
```bash
cd backend && mvn verify                                   # idempotency, ownership, step-up, funds
cd ai-service && pip install -r requirements-dev.txt -r requirements.txt && pytest
```

## Performance metrics
Run `scripts/load_test.py` and record your own numbers here (they depend on your machine and Sarvam latency):

| Metric | How to measure | Result |
|---|---|---|
| Turn latency p50 / p95 | `load_test.py`, `bv_turn_latency_seconds` | _fill in_ |
| Bank API failure rate | `bv_bank_api_calls_total{status!="ok"}` | _fill in_ |
| Task completion rate | `bv_tasks_total{outcome="completed"}` ÷ all | _fill in_ |

## Production notes (honest scope)
This is a portfolio-grade reference, not a certified banking system. Before real use: PINs via DTMF/OTP rather than speech, Flyway migrations instead of `ddl-auto: update`, secrets in AWS Secrets Manager, TLS everywhere, PII-safe log pipeline, Kafka outbox for audit events, and speaker verification / fraud checks.

## Repo layout
```
backend/      Spring Boot 3 (Java 21): JWT auth, accounts, transfers (idempotent), loans, audit, Swagger
ai-service/   FastAPI: agent, NLU, Sarvam clients, Redis memory, circuit breaker, SSE dashboard
docs/         conversations, scenarios, interview notes, AWS deployment
scripts/      demo + load test
.github/      CI (build, test, docker build)
```
