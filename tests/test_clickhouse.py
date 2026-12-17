import time
import uuid

from app.telemetry.clickhouse_logger import ClickHouseTelemetryLogger


def test_clickhouse_telemetry_persistence():
    logger = ClickHouseTelemetryLogger()

    request_id = f"pytest-{uuid.uuid4()}"

    event = {
        "request_id": request_id,
        "original_prompt": "ClickHouse integration test",
        "sanitized_prompt": "ClickHouse integration test",
        "status": "PASSED",
        "risk_score": 0.0,
        "is_safe": True,
        "redactions_count": 0,
        "redactions_breakdown": {},
        "violations": [],
        "execution_time_ms": 5.0,
        "user_id": "pytest-user",
        "tenant_id": "pytest-tenant",
        "timestamp": time.time(),
    }

    try:
        assert logger.log_event(event) is True

        result = logger.client.query(
            f"""
            SELECT request_id, user_id, tenant_id
            FROM {logger.db}.guardrail_events
            WHERE request_id = %(request_id)s
            """,
            parameters={"request_id": request_id},
        )

        assert len(result.result_rows) == 1
        assert result.result_rows[0][0] == request_id
        assert result.result_rows[0][1] == "pytest-user"
        assert result.result_rows[0][2] == "pytest-tenant"

    finally:
        logger.client.command(
            f"""
            ALTER TABLE {logger.db}.guardrail_events
            DELETE WHERE request_id = %(request_id)s
            """,
            parameters={"request_id": request_id},
        )