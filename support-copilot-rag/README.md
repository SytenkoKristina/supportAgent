# Support Copilot RAG (MVP)

Support automation backend using LLM + RAG.

## Features

- Ingest markdown/text support docs into Qdrant
- Retrieve top relevant chunks by vector similarity
- Generate grounded answer via LLM
- Return confidence + escalation flag
- Web chat UI at `/`
- Conversation persistence in SQL database
- Operator approval flow with drafts in `/admin`

## Stack

- Python + FastAPI
- OpenAI API (chat + embeddings)
- Qdrant (vector DB)

## Quickstart

1. Install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

1. Configure environment:

```bash
cp .env.example .env
```

Fill `OPENAI_API_KEY` in `.env`.

1. Start Qdrant:

```bash
docker compose up -d
```

1. Ingest documents:

```bash
python -m scripts.ingest
```

1. Run API:

```bash
uvicorn app.main:app --reload
```

1. Test:

```bash
curl -X POST http://127.0.0.1:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"Как вернуть деньги за подписку?"}'
```

1. Open web interfaces:

- Chat: `http://127.0.0.1:8000/`
- Operator admin: `http://127.0.0.1:8000/admin`

## API

### `POST /ask`

Request:

```json
{
  "question": "User question text"
}
```

### `POST /chat/send`

Request:

```json
{
  "question": "Не пришло письмо для сброса пароля",
  "conversation_id": null,
  "require_operator_approval": true
}
```

Behavior:

- saves user message in DB
- creates assistant response as `assistant_draft` if approval is required
- operator can edit/approve draft in `/admin`

Response (example):

```json
{
  "answer": "You can request a refund within 14 days if usage is below 2 hours.",
  "confidence": 0.82,
  "used_context": true,
  "escalation_required": false,
  "sources": [
    {
      "source": "faq.md",
      "score": 0.82,
      "text": "Standard subscription refunds are possible within 14 days..."
    }
  ]
}
```

