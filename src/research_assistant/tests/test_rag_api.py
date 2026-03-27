import requests

BASE_URL = "http://127.0.0.1:8000"
RAG_ENDPOINT = f"{BASE_URL}/api/v1/rag/query"


def test_attention_is_all_you_need_query():
    payload = {
        "query": "what was the embedding dimension of transformer used in attention is all you need paper"
    }

    response = requests.post(RAG_ENDPOINT, json=payload, timeout=120)
    assert response.status_code == 200, response.text

    data = response.json()

    assert data["paper_title"]
    assert "attention is all you need" in data["paper_title"].lower()
    assert data["paper_id"]
    assert data["answer"]
    assert "512" in data["answer"] or "dimension 512" in data["answer"].lower()
    assert len(data["sources"]) > 0


def test_autonomous_vehicles_query():
    payload = {
        "query": "what are autonomous vehicles"
    }

    response = requests.post(RAG_ENDPOINT, json=payload, timeout=120)
    assert response.status_code == 200, response.text

    data = response.json()

    assert data["paper_title"]
    assert data["paper_id"]
    assert data["answer"]
    assert "autonomous" in data["answer"].lower()
    assert len(data["sources"]) > 0