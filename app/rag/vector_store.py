import logging
from typing import List, Dict, Any

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer

from app.config import settings

log = logging.getLogger(__name__)


class VectorStoreEngine:
    """
    Vector store abstraction for the AegisFlow RAG pipeline.

    The current implementation uses a small local demo knowledge base.
    Qdrant-backed embedding and similarity search will replace this
    implementation in the next stage.
    """

    def __init__(self):
        self.collection_name = settings.QDRANT_COLLECTION_NAME
        self.vector_size = 384

        # Local embedding model. No external embedding API is required.
        self.embedding_model = SentenceTransformer(
            "sentence-transformers/all-MiniLM-L6-v2"
        )

        # Connect to the Qdrant service configured for the environment.
        self.client = QdrantClient(
            host=settings.QDRANT_HOST,
            port=settings.QDRANT_PORT,
        )

        self._ensure_collection()
        self.is_connected = True

        log.info(
            "Initialized VectorStoreEngine for Qdrant collection '%s'",
            self.collection_name,
        )

    def _ensure_collection(self):
        """
        Create the Qdrant collection if it does not already exist.
        """

        collections = self.client.get_collections().collections
        collection_names = [collection.name for collection in collections]

        if self.collection_name not in collection_names:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.vector_size,
                    distance=Distance.COSINE,
                ),
            )

            log.info(
                "Created Qdrant collection '%s'",
                self.collection_name,
            )
        else:
            log.info(
                "Qdrant collection '%s' already exists",
                self.collection_name,
            )
    def search_relevant_context(
        self,
        query: str,
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Return demo knowledge-base chunks for local development.

        This temporary implementation keeps the API contract stable while
        the Qdrant-backed retrieval layer is being integrated.
        """

        demo_knowledge = [
            {
                "chunk_id": "kb_doc_101",
                "content": (
                    "Customer support tickets containing sensitive personal "
                    "information must be redacted before being processed by "
                    "external AI services."
                ),
                "score": 0.94,
                "source": "data_security_policy.md",
            },
            {
                "chunk_id": "kb_doc_204",
                "content": (
                    "Background processing services should use idempotent "
                    "operations and retry policies to safely recover from "
                    "temporary failures."
                ),
                "score": 0.89,
                "source": "backend_reliability_guide.md",
            },
            {
                "chunk_id": "kb_doc_309",
                "content": (
                    "AI request telemetry should capture request identifiers, "
                    "latency, policy decisions, and redaction counts without "
                    "persisting raw sensitive prompt data."
                ),
                "score": 0.85,
                "source": "ai_observability_standard.md",
            },
        ]

        return demo_knowledge[:top_k]
