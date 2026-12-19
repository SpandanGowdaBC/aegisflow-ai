import json
import logging
from datetime import datetime, timezone
from typing import Dict, Any

import clickhouse_connect

from app.config import settings

log = logging.getLogger(__name__)


class ClickHouseTelemetryLogger:
    """
    ClickHouse telemetry engine.

    Persists guardrail evaluation metrics, latency,
    redaction counts, and policy results for analytics.
    """

    def __init__(self):
        self.host = settings.CLICKHOUSE_HOST
        self.port = settings.CLICKHOUSE_PORT
        self.db = settings.CLICKHOUSE_DB

        # Connect to the default database first so we can create
        # the telemetry database when the application starts.
        self.client = clickhouse_connect.get_client(
            host=self.host,
            port=self.port,
            database="default",
        )

        self._ensure_database()
        self._ensure_table()

        log.info(
            "ClickHouse Logger connected to %s:%s/%s",
            self.host,
            self.port,
            self.db,
        )

    def _ensure_database(self):
        """
        Create the telemetry database if it does not already exist.
        """
        self.client.command(
            f"CREATE DATABASE IF NOT EXISTS {self.db}"
        )

    def _ensure_table(self):
        """
        Create the guardrail telemetry table if it does not already exist.
        """
        self.client.command(
            f"""
            CREATE TABLE IF NOT EXISTS {self.db}.guardrail_events
            (
                request_id String,
                original_prompt String,
                sanitized_prompt String,
                status LowCardinality(String),
                risk_score Float64,
                is_safe Bool,
                redactions_count UInt32,
                redactions_breakdown String,
                violations String,
                execution_time_ms Float64,
                user_id String,
                tenant_id String,
                event_timestamp DateTime64(3, 'UTC')
            )
            ENGINE = MergeTree
            ORDER BY (tenant_id, event_timestamp, request_id)
            """
        )

        log.info(
            "ClickHouse table ready: %s.guardrail_events",
            self.db,
        )

    def log_event(self, event_data: Dict[str, Any]) -> bool:
        """
        Persist one guardrail telemetry event to ClickHouse.
        """
        try:
            timestamp = event_data.get("timestamp")

            if timestamp is not None:
                event_timestamp = datetime.fromtimestamp(
                    timestamp,
                    tz=timezone.utc,
                )
            else:
                event_timestamp = datetime.now(timezone.utc)

            row = [
                event_data.get("request_id", ""),
                event_data.get("original_prompt", ""),
                event_data.get("sanitized_prompt", ""),
                event_data.get("status", ""),
                float(event_data.get("risk_score", 0.0)),
                bool(event_data.get("is_safe", False)),
                int(event_data.get("redactions_count", 0)),
                json.dumps(event_data.get("redactions_breakdown", {})),
                json.dumps(event_data.get("violations", [])),
                float(event_data.get("execution_time_ms", 0.0)),
                event_data.get("user_id") or "",
                event_data.get("tenant_id") or "",
                event_timestamp,
            ]

            self.client.insert(
                f"{self.db}.guardrail_events",
                [row],
                column_names=[
                    "request_id",
                    "original_prompt",
                    "sanitized_prompt",
                    "status",
                    "risk_score",
                    "is_safe",
                    "redactions_count",
                    "redactions_breakdown",
                    "violations",
                    "execution_time_ms",
                    "user_id",
                    "tenant_id",
                    "event_timestamp",
                ],
            )

            log.info(
                "Persisted guardrail event %s to ClickHouse",
                event_data.get("request_id"),
            )

            return True

        except Exception:
            log.exception(
                "Failed to persist guardrail event to ClickHouse"
            )
            return False

    def get_stats(self) -> Dict[str, Any]:
        """
        Return aggregated telemetry statistics from ClickHouse.
        """
        try:
            result = self.client.query(
                f"""
                SELECT
                    count() AS total_requests_processed,
                    countIf(status != 'PASSED') AS blocked_injections,
                    sum(redactions_count) AS total_pii_redacted,
                    if(count() = 0, 0, round(avg(execution_time_ms), 2)) AS average_latency_ms
                FROM {self.db}.guardrail_events
                """
            )

            row = result.result_rows[0]

            return {
                "total_requests_processed": row[0],
                "blocked_injections": row[1],
                "total_pii_redacted": row[2],
                "average_latency_ms": row[3],
                "active_telemetry_stream":
                    "kafka:aegis.telemetry.events -> "
                    "ClickHouse:aegisflow_telemetry",
            }

        except Exception:
            log.exception(
                "Failed to retrieve telemetry stats from ClickHouse"
            )

            return {
                "total_requests_processed": 0,
                "blocked_injections": 0,
                "total_pii_redacted": 0,
                "average_latency_ms": 0.0,
                "active_telemetry_stream": "unavailable",
            }