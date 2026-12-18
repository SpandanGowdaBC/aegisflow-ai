# AegisFlow-AI 🛡️⚡

> Enterprise AI Guardrails, Grounded RAG Retrieval & Real-Time Telemetry Pipeline

AegisFlow-AI is a containerized FastAPI backend for securing, grounding, and observing AI requests.

It combines PII and secret redaction, prompt-injection policy checks, Qdrant semantic retrieval, Redis-backed rate limiting, Kafka telemetry streaming, and ClickHouse analytics in one Docker Compose environment.

## Core Features

- **PII & Secret Redaction** — detects emails, phone numbers, SSNs, credit cards, API keys, tokens, passwords, and JWTs.
- **Prompt Injection Detection** — evaluates suspicious prompts and produces policy violations and risk scores.
- **Grounded RAG Retrieval** — embeds queries with SentenceTransformers and performs cosine-similarity search in Qdrant.
- **Redis Rate Limiting** — shared sliding-window rate limiting across application instances.
- **Kafka Telemetry** — publishes guardrail telemetry events to `aegis.telemetry.events`.
- **ClickHouse Persistence** — stores structured telemetry for analytical queries.
- **Telemetry Analytics API** — exposes request, redaction, policy, and latency statistics.
- **Dockerized Infrastructure** — FastAPI, Qdrant, Kafka, Zookeeper, ClickHouse, and Redis.
- **Automated CI** — GitHub Actions builds the stack and executes the integration test suite on pushes and pull requests.

---

## Architecture

```text
                         ┌───────────────────┐
                         │   Client / User   │
                         └─────────┬─────────┘
                                   │
                                   ▼
                         ┌───────────────────┐
                         │      FastAPI      │
                         │   AegisFlow-AI    │
                         └─────────┬─────────┘
                                   │
              ┌────────────────────┼────────────────────┐
              │                    │                    │
              ▼                    ▼                    ▼
      ┌──────────────┐     ┌──────────────┐     ┌──────────────┐
      │  Guardrails  │     │     RAG      │     │ Rate Limiter │
      │ PII + Policy │     │SentenceTrans.│     │    Redis     │
      └──────┬───────┘     └──────┬───────┘     └──────────────┘
             │                     │
             │                     ▼
             │              ┌──────────────┐
             │              │    Qdrant    │
             │              │ Vector Store │
             │              └──────────────┘
             │
             ▼
      ┌──────────────┐
      │    Kafka     │
      │  Telemetry   │
      └──────────────┘

             │
             ▼
      ┌──────────────┐
      │  ClickHouse  │
      │  Analytics   │
      └──────────────┘
```

---

## Technology Stack

| Component | Technology |
|---|---|
| API | Python 3.11, FastAPI |
| Configuration | Pydantic Settings v2 |
| Embeddings | SentenceTransformers |
| Vector Database | Qdrant |
| Rate Limiting | Redis |
| Event Streaming | Apache Kafka |
| Analytics | ClickHouse |
| Testing | pytest |
| Containers | Docker Compose |
| CI | GitHub Actions |

---

## Quick Start

### Prerequisites

Install:

- Docker
- Docker Compose
- Git

### Clone the repository

```bash
git clone https://github.com/SpandanGowdaBC/aegisflow-ai.git
cd aegisflow-ai
```

### Start the complete stack

```bash
docker compose up -d --build
```

Docker Compose starts:

- FastAPI application
- Qdrant
- Redis
- Kafka
- Zookeeper
- ClickHouse

The API is available at:

```text
http://localhost:8000
```

Interactive FastAPI documentation:

```text
http://localhost:8000/docs
```

---

## API Endpoints

### Health

```http
GET /health
```

Checks the application and infrastructure health.

### Guardrail Analysis

```http
POST /v1/guardrails/analyze
```

Example request:

```json
{
  "prompt": "My email is user@example.com and API key is secret_1234567890abcdef",
  "user_id": "user-101",
  "tenant_id": "tenant-acme"
}
```

The guardrail pipeline performs:

1. PII and secret redaction
2. Policy evaluation
3. Risk scoring
4. Telemetry publishing
5. ClickHouse persistence

Example sanitized content:

```text
My email is [REDACTED_EMAIL] and [REDACTED_API_KEY]
```

### Grounded RAG Search

```http
POST /v1/rag/query
```

Example:

```json
{
  "query": "How should sensitive customer information be handled?",
  "top_k": 3
}
```

Queries are embedded with `all-MiniLM-L6-v2` and searched against the Qdrant knowledge base using cosine similarity.

### Telemetry Statistics

```http
GET /v1/telemetry/stats
```

Provides aggregated ClickHouse metrics including:

- Total requests processed
- Policy events
- PII redactions
- Average processing latency
- Active telemetry stream

---

## Telemetry Pipeline

Guardrail requests generate structured telemetry containing information such as:

```text
request_id
status
risk_score
is_safe
redactions_count
redactions_breakdown
violations
execution_time_ms
user_id
tenant_id
timestamp
```

Events are published to:

```text
Kafka topic: aegis.telemetry.events
```

and persisted in:

```text
ClickHouse database: aegisflow_telemetry
Table: guardrail_events
```

---

## Redis Rate Limiting

AegisFlow uses a Redis sorted-set sliding window.

Rate-limit keys follow:

```text
aegisflow:rate_limit:<tenant_id>
```

Using Redis instead of process-local memory allows rate-limit state to be shared between multiple application instances.

---

## Testing

Run the complete integration suite inside the application container:

```bash
docker compose exec app pytest -v
```

The automated suite currently validates:

- ClickHouse telemetry persistence
- PII and API-key redaction
- Prompt-injection policy detection
- Hallucination/faithfulness scoring
- Redis rate limiting
- Qdrant semantic retrieval

Kafka publishing has also been verified against the running Kafka broker.

---

## Continuous Integration

GitHub Actions automatically runs the integration pipeline for pushes and pull requests targeting `main`.

The workflow:

```text
Checkout
   ↓
Build Docker infrastructure
   ↓
Start services
   ↓
Run pytest integration suite
   ↓
Collect logs on failure
   ↓
Clean up containers
```

This validates the application against real containerized infrastructure rather than only mocked dependencies.

---

## Project Structure

```text
aegisflow-ai/
├── app/
│   ├── guardrails/
│   ├── middleware/
│   ├── rag/
│   ├── telemetry/
│   ├── config.py
│   └── main.py
├── tests/
├── .github/
│   └── workflows/
│       └── ci.yml
├── docker-compose.yml
├── Dockerfile
├── pytest.ini
├── requirements.txt
└── README.md
```

---

## Current Verification Status

The current implementation has been verified with real containerized dependencies for:

- Qdrant semantic search
- Redis rate limiting
- Kafka telemetry publishing
- ClickHouse telemetry persistence
- Guardrail processing
- Docker Compose startup
- Automated GitHub Actions integration testing

---

## Author

**Spandan Gowda B C**

GitHub: [@SpandanGowdaBC](https://github.com/SpandanGowdaBC)

Repository: [AegisFlow-AI](https://github.com/SpandanGowdaBC/aegisflow-ai)