from pathlib import Path
from uuid import uuid4

from qdrant_client import QdrantClient
from qdrant_client.http import models

from app.config import settings
from app.services.rag import embed_text, ensure_collection


def chunk_text(text: str, size: int, overlap: int) -> list[str]:
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + size)
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end == len(text):
            break
        start = max(0, end - overlap)
    return chunks


def ingest_docs(data_dir: Path) -> None:
    client = QdrantClient(url=settings.qdrant_url)
    docs = sorted(
        [p for p in data_dir.rglob("*") if p.is_file() and p.suffix.lower() in {".md", ".txt"}]
    )
    if not docs:
        print("No docs found in data/docs")
        return

    probe_vector = embed_text("vector-size-probe")
    ensure_collection(len(probe_vector))

    points: list[models.PointStruct] = []
    for doc in docs:
        text = doc.read_text(encoding="utf-8", errors="ignore")
        for chunk in chunk_text(text, settings.chunk_size, settings.chunk_overlap):
            vector = embed_text(chunk)
            points.append(
                models.PointStruct(
                    id=str(uuid4()),
                    vector=vector,
                    payload={"source": doc.name, "text": chunk},
                )
            )

    if points:
        client.upsert(collection_name=settings.qdrant_collection, points=points)
        print(f"Ingested {len(points)} chunks from {len(docs)} documents.")


if __name__ == "__main__":
    ingest_docs(Path("data/docs"))
