from fastapi import Depends, FastAPI, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.db import Base, engine, get_db
from app.db_models import Message
from app.models.schemas import (
    AskRequest,
    AskResponse,
    ChatMessage,
    ChatSendRequest,
    ChatSendResponse,
    SourceChunk,
)
from app.services.chat import (
    approve_draft,
    list_conversation_messages,
    list_pending_drafts,
    process_user_message,
)
from app.services.rag import answer_question

app = FastAPI(title="Support Copilot RAG API", version="0.1.0")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)


@app.get("/health")
def healthcheck() -> dict:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest) -> AskResponse:
    try:
        result = answer_question(payload.question)
        return AskResponse(
            answer=result["answer"],
            confidence=result["confidence"],
            used_context=result["used_context"],
            escalation_required=result["escalation_required"],
            sources=[SourceChunk(**s) for s in result["sources"]],
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RAG pipeline failed: {exc}") from exc


@app.post("/chat/send", response_model=ChatSendResponse)
def chat_send(payload: ChatSendRequest, db: Session = Depends(get_db)) -> ChatSendResponse:
    try:
        result = process_user_message(
            db=db,
            question=payload.question,
            conversation_id=payload.conversation_id,
            require_operator_approval=payload.require_operator_approval,
        )
        return ChatSendResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat processing failed: {exc}") from exc


@app.get("/chat/{conversation_id}", response_model=list[ChatMessage])
def chat_history(conversation_id: int, db: Session = Depends(get_db)) -> list[ChatMessage]:
    messages = list_conversation_messages(db, conversation_id)
    return [
        ChatMessage(id=m.id, role=m.role, content=m.content, confidence=m.confidence)
        for m in messages
    ]


@app.get("/", response_class=HTMLResponse)
def chat_page() -> str:
    return """
    <!doctype html>
    <html>
      <head>
        <meta charset="utf-8" />
        <title>Support Copilot Chat</title>
      </head>
      <body style="font-family: Arial; max-width: 760px; margin: 40px auto;">
        <h2>Support Copilot</h2>
        <p>Введите вопрос и получите ответ из базы знаний.</p>
        <form method="post" action="/chat/send-form">
          <label>Question</label><br />
          <textarea name="question" rows="6" style="width:100%;"></textarea><br /><br />
          <label><input type="checkbox" name="require_operator_approval" /> Require operator approval</label><br /><br />
          <button type="submit">Send</button>
        </form>
        <p style="margin-top: 20px;"><a href="/admin">Open operator admin</a></p>
      </body>
    </html>
    """


@app.post("/chat/send-form", response_class=HTMLResponse)
def chat_send_form(
    question: str = Form(...),
    require_operator_approval: str | None = Form(None),
    db: Session = Depends(get_db),
) -> str:
    result = process_user_message(
        db=db,
        question=question,
        require_operator_approval=require_operator_approval is not None,
    )
    return f"""
    <!doctype html>
    <html>
      <head><meta charset="utf-8" /><title>Support Copilot Result</title></head>
      <body style="font-family: Arial; max-width: 760px; margin: 40px auto;">
        <h2>Answer</h2>
        <p><b>Status:</b> {result["status"]}</p>
        <p><b>Confidence:</b> {result["confidence"]}</p>
        <pre style="white-space: pre-wrap;">{result["answer"]}</pre>
        <p><a href="/">Back to chat</a> | <a href="/admin">Open admin</a></p>
      </body>
    </html>
    """


@app.get("/admin", response_class=HTMLResponse)
def admin_page(db: Session = Depends(get_db)) -> str:
    drafts = list_pending_drafts(db)
    rows = []
    for draft in drafts:
        rows.append(
            f"""
            <div style="border:1px solid #ddd; padding:12px; margin:12px 0;">
              <p><b>Draft #{draft.id}</b> conversation={draft.conversation_id} confidence={draft.confidence}</p>
              <form method="post" action="/admin/approve/{draft.id}">
                <textarea name="edited_content" rows="5" style="width:100%;">{draft.content}</textarea><br /><br />
                <button type="submit">Approve and send</button>
              </form>
            </div>
            """
        )

    draft_html = "".join(rows) if rows else "<p>No pending drafts.</p>"
    return f"""
    <!doctype html>
    <html>
      <head><meta charset="utf-8" /><title>Operator Admin</title></head>
      <body style="font-family: Arial; max-width: 900px; margin: 40px auto;">
        <h2>Operator Admin</h2>
        <p>Approve or edit pending assistant drafts.</p>
        {draft_html}
        <p><a href="/">Back to chat</a></p>
      </body>
    </html>
    """


@app.post("/admin/approve/{message_id}")
def admin_approve(
    message_id: int,
    edited_content: str = Form(""),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    message: Message | None = approve_draft(db, message_id, edited_content.strip() or None)
    if message is None:
        raise HTTPException(status_code=404, detail="Draft not found")
    return RedirectResponse(url="/admin", status_code=303)
