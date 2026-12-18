import time
import uuid
import logging
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, HTTPException, status, Depends, Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from app.config import settings
from app.guardrails.pii_redactor import PIIRedactor
from app.guardrails.policy_checker import PolicyChecker
from app.guardrails.hallucination_scorer import HallucinationScorer
from app.middleware.rate_limiter import RedisTokenBucketRateLimiter
from app.schemas.guardrail_schemas import (
    PromptRequest, GuardrailResponse, RAGQueryRequest, RAGQueryResponse
)
from app.rag.vector_store import VectorStoreEngine
from app.telemetry.kafka_producer import KafkaTelemetryProducer
from app.telemetry.clickhouse_logger import ClickHouseTelemetryLogger

# Configure Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("AegisFlow")

# Initialize FastAPI App
app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="Enterprise RAG Retrieval Engine & Real-Time AI Guardrail Middleware"
)

# Mount Static Files
static_dir = os.path.join(os.path.dirname(__file__), "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Initialize Core Services
pii_redactor = PIIRedactor()
policy_checker = PolicyChecker()
hallucination_scorer = HallucinationScorer()
rate_limiter = RedisTokenBucketRateLimiter(rate_limit=100, window_seconds=60)
vector_store = VectorStoreEngine()
kafka_producer = KafkaTelemetryProducer()
clickhouse_logger = ClickHouseTelemetryLogger()

@app.get("/", tags=["Dashboard"])
def get_dashboard():
    index_path = os.path.join(static_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"app": settings.APP_NAME, "status": "HEALTHY", "version": "1.0.0"}

@app.get("/health", tags=["Health Check"])
def health_check():
    return {
        "app": settings.APP_NAME,
        "status": "HEALTHY",
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0"
    }

@app.post("/v1/guardrails/analyze", response_model=GuardrailResponse, tags=["Guardrails Engine"])
def analyze_prompt(payload: PromptRequest):
    if os.getenv("PUBLIC_DEMO") == "true":
        if len(payload.prompt) > 2000:
            raise HTTPException(413, "Prompt too long")
        payload.tenant_id = "public"
        payload.user_id = "anonymous"
    if not rate_limiter.is_allowed(payload.tenant_id or "default"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded for tenant")

    start_time = time.time()
    req_id = f"req_{uuid.uuid4().hex[:10]}"

    # Step 1: PII & Secret Redaction
    sanitized_prompt, redaction_count, breakdown = pii_redactor.redact(payload.prompt)

    # Step 2: Policy & Prompt Injection Evaluation
    policy_result = policy_checker.evaluate(sanitized_prompt)

    execution_time_ms = round((time.time() - start_time) * 1000, 2)

    response_data = {
        "request_id": req_id,
        "original_prompt": payload.prompt,
        "sanitized_prompt": sanitized_prompt,
        "status": policy_result["status"],
        "risk_score": policy_result["risk_score"],
        "is_safe": policy_result["is_safe"],
        "redactions_count": redaction_count,
        "redactions_breakdown": breakdown,
        "violations": policy_result["violations"],
        "execution_time_ms": execution_time_ms
    }

    # Step 3: Stream Telemetry Events to Kafka & ClickHouse
    telemetry_payload = {
        **response_data,
        "user_id": payload.user_id,
        "tenant_id": payload.tenant_id,
        "timestamp": time.time()
    }
    # Never send raw prompts or visitor identifiers to telemetry.
    for field in ("original_prompt", "sanitized_prompt", "user_id"):
        telemetry_payload.pop(field, None)
    kafka_producer.publish(telemetry_payload)
    clickhouse_logger.log_event(telemetry_payload)

    return response_data

@app.post("/v1/rag/query", response_model=RAGQueryResponse, tags=["RAG Engine"])
def query_rag(payload: RAGQueryRequest):
    if os.getenv("PUBLIC_DEMO") == "true":
        if len(payload.query) > 500:
            raise HTTPException(413, "Query too long")
        if not rate_limiter.is_allowed("public-search"):
            raise HTTPException(429, "Please retry later")
    chunks = vector_store.search_relevant_context(payload.query, payload.top_k or 3)
    return {
        "query": payload.query,
        "grounded_chunks": chunks,
        "total_retrieved": len(chunks)
    }

@app.get("/v1/telemetry/stats", tags=["Telemetry Metrics"])
def get_telemetry_stats():
    return clickhouse_logger.get_stats()