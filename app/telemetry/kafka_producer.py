import json
import logging
from typing import Dict, Any

from confluent_kafka import Producer

from app.config import settings

log = logging.getLogger(__name__)


class KafkaTelemetryProducer:
    """
    Kafka producer for streaming Guardrail and RAG telemetry events.
    """

    def __init__(self):
        self.bootstrap_servers = settings.KAFKA_BOOTSTRAP_SERVERS
        self.topic = settings.KAFKA_TELEMETRY_TOPIC

        self.producer = Producer(
            {
                "bootstrap.servers": self.bootstrap_servers,
            }
        )

        log.info(
            "Kafka Producer initialized for topic '%s' at %s",
            self.topic,
            self.bootstrap_servers,
        )

    def _delivery_report(self, err, msg):
        """
        Handle Kafka delivery acknowledgements.
        """
        if err is not None:
            log.error("Kafka message delivery failed: %s", err)
        else:
            log.info(
                "Kafka message delivered to topic '%s' partition %s offset %s",
                msg.topic(),
                msg.partition(),
                msg.offset(),
            )

    def publish(self, payload: Dict[str, Any]) -> bool:
        """
        Publish a telemetry JSON payload to Kafka.
        """
        try:
            message = json.dumps(payload).encode("utf-8")

            self.producer.produce(
                topic=self.topic,
                value=message,
                callback=self._delivery_report,
            )

            # Trigger delivery callbacks without blocking every API request.
            self.producer.poll(0)

            return True

        except Exception:
            log.exception("Kafka publish error")
            return False