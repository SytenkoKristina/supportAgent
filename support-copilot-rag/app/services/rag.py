from typing import Dict, List

from qdrant_client import QdrantClient
from qdrant_client.http import models
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import settings
from app.services.openai_client import client as openai_client


qdrant = QdrantClient(url=settings.qdrant_url)


@retry(wait=wait_exponential(multiplier=1, min=1, max=8), stop=stop_after_attempt(3))
def embed_text(text: str) -> List[float]:
    response = openai_client.embeddings.create(
        model=settings.openai_embedding_model,
        input=text,
    )
    return response.data[0].embedding


def ensure_collection(vector_size: int) -> None:
    existing = [c.name for c in qdrant.get_collections().collections]
    if settings.qdrant_collection in existing:
        return

    qdrant.create_collection(
        collection_name=settings.qdrant_collection,
        vectors_config=models.VectorParams(
            size=vector_size,
            distance=models.Distance.COSINE,
        ),
    )


def retrieve_context(question: str, limit: int | None = None) -> List[Dict]:
    query_vector = embed_text(question)
    results = qdrant.query_points(
        collection_name=settings.qdrant_collection,
        query=query_vector,
        limit=limit or settings.top_k,
        with_payload=True,
    ).points

    chunks: List[Dict] = []
    for hit in results:
        payload = hit.payload or {}
        chunks.append(
            {
                "source": payload.get("source", "unknown"),
                "text": payload.get("text", ""),
                "score": float(hit.score or 0.0),
            }
        )
    return chunks


def build_prompt(question: str, contexts: List[Dict]) -> str:
    context_blocks = []
    for idx, chunk in enumerate(contexts, start=1):
        context_blocks.append(
            f"[{idx}] source={chunk['source']} score={chunk['score']:.4f}\n{chunk['text']}"
        )
    context_text = "\n\n".join(context_blocks) if context_blocks else "No context found."

    return (
        "You are a customer support assistant.\n"
        "Rules:\n"
        "- Use only provided context.\n"
        "- If context is insufficient, explicitly say you need a human agent.\n"
        "- Be concise and practical.\n\n"
        f"Customer question:\n{question}\n\n"
        f"Knowledge context:\n{context_text}\n\n"
        "Answer:"
    )


def answer_question(question: str) -> Dict:
    contexts = retrieve_context(question)
    prompt = build_prompt(question, contexts)

    completion = openai_client.chat.completions.create(
        model=settings.openai_model,
        temperature=0.2,
        messages=[
            {"role": "system", "content": "You provide grounded support answers."},
            {"role": "user", "content": prompt},
        ],
    )
    answer = completion.choices[0].message.content or ""

    top_score = contexts[0]["score"] if contexts else 0.0
    confidence = max(0.0, min(1.0, top_score))
    escalation_required = confidence < 0.45 or "human agent" in answer.lower()

    return {
        "answer": answer.strip(),
        "confidence": round(confidence, 3),
        "used_context": len(contexts) > 0,
        "escalation_required": escalation_required,
        "sources": contexts,
    }
