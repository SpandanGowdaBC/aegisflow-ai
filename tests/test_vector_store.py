from app.rag.vector_store import VectorStoreEngine


def test_qdrant_semantic_search():
    vector_store = VectorStoreEngine()

    results = vector_store.search_relevant_context(
        query="How should sensitive customer information be handled?",
        top_k=3,
    )

    assert len(results) == 3

    # The security policy should be the most relevant result.
    top_result = results[0]

    assert top_result["chunk_id"] == "101"
    assert top_result["source"] == "data_security_policy.md"
    assert "redacted" in top_result["content"].lower()
    assert top_result["score"] > 0