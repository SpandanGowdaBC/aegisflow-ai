import logging
from typing import List, Dict, Any

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from qdrant_client.http.exceptions import UnexpectedResponse
from sentence_transformers import SentenceTransformer

from app.config import settings

log = logging.getLogger(__name__)


class VectorStoreEngine:
    """
    Qdrant-backed vector store for the AegisFlow RAG pipeline.

    Documents and queries are embedded with SentenceTransformers
    and retrieved using cosine similarity search.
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
        self._seed_knowledge_base()
        self.is_connected = True

        log.info(
            "Initialized VectorStoreEngine for Qdrant collection '%s'",
            self.collection_name,
        )

    def _ensure_collection(self):
        """
        Create the Qdrant collection if it does not already exist.
        Handles concurrent collection creation safely.
        """

        collections = self.client.get_collections().collections
        collection_names = [collection.name for collection in collections]

        if self.collection_name not in collection_names:
            try:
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

            except UnexpectedResponse as exc:
                if exc.status_code != 409:
                    raise

                log.info(
                    "Qdrant collection '%s' was created concurrently",
                    self.collection_name,
                )
        else:
            log.info(
                "Qdrant collection '%s' already exists",
                self.collection_name,
            )


    def _seed_knowledge_base(self):
        """
        Add demo documents to Qdrant when the collection is empty.
        """

        collection_info = self.client.get_collection(
            collection_name=self.collection_name
        )

        if collection_info.points_count > 0:
            log.info("Knowledge base already contains documents")
            return

        documents = [
            {
                "id": 101,
                "content": (
                    "Customer support tickets containing sensitive personal "
                    "information must be redacted before being processed by "
                    "external AI services."
                ),
                "source": "data_security_policy.md",
            },
            {
                "id": 204,
                "content": (
                    "Background processing services should use idempotent "
                    "operations and retry policies to safely recover from "
                    "temporary failures."
                ),
                "source": "backend_reliability_guide.md",
            },
            {
                "id": 309,
                "content": (
                    "AI request telemetry should capture request identifiers, "
                    "latency, policy decisions, and redaction counts without "
                    "persisting raw sensitive prompt data."
                ),
                "source": "ai_observability_standard.md",
            },
        ]

        points = []

        for document in documents:
            embedding = self.embedding_model.encode(
                document["content"]
            ).tolist()

            points.append(
                PointStruct(
                    id=document["id"],
                    vector=embedding,
                    payload={
                        "content": document["content"],
                        "source": document["source"],
                    },
                )
            )

        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
        )

        log.info(
            "Seeded %d documents into Qdrant",
            len(points),
        )
    def search_relevant_context(
        self,
        query: str,
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Perform semantic similarity search against Qdrant.
        """

        query_vector = self.embedding_model.encode(query).tolist()

        search_results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector,
            limit=top_k,
        )

        grounded_chunks = []

        for result in search_results:
            grounded_chunks.append(
                {
                    "chunk_id": str(result.id),
                    "content": result.payload.get("content", ""),
                    "score": round(float(result.score), 4),
                    "source": result.payload.get("source", "unknown"),
                }
            )

        return grounded_chunks

