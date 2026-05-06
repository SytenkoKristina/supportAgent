from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db_models import Conversation, Message
from app.services.rag import answer_question


def get_or_create_conversation(db: Session, conversation_id: int | None, first_question: str) -> Conversation:
    if conversation_id is not None:
        conversation = db.get(Conversation, conversation_id)
        if conversation:
            return conversation

    title = first_question[:80].strip() or "New conversation"
    conversation = Conversation(title=title)
    db.add(conversation)
    db.flush()
    return conversation


def process_user_message(
    db: Session,
    question: str,
    conversation_id: int | None = None,
    require_operator_approval: bool = False,
) -> dict:
    conversation = get_or_create_conversation(db, conversation_id, question)

    db.add(Message(conversation_id=conversation.id, role="user", content=question))
    result = answer_question(question)

    assistant_role = "assistant_draft" if require_operator_approval else "assistant"
    assistant_message = Message(
        conversation_id=conversation.id,
        role=assistant_role,
        content=result["answer"],
        confidence=result["confidence"],
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)

    return {
        "conversation_id": conversation.id,
        "status": "draft" if require_operator_approval else "sent",
        "answer": result["answer"],
        "confidence": result["confidence"],
        "draft_message_id": assistant_message.id if require_operator_approval else None,
    }


def list_conversation_messages(db: Session, conversation_id: int) -> list[Message]:
    stmt = (
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc(), Message.id.asc())
    )
    return list(db.scalars(stmt).all())


def list_pending_drafts(db: Session) -> list[Message]:
    stmt = select(Message).where(Message.role == "assistant_draft").order_by(Message.created_at.asc())
    return list(db.scalars(stmt).all())


def approve_draft(db: Session, message_id: int, edited_content: str | None = None) -> Message | None:
    message = db.get(Message, message_id)
    if not message or message.role != "assistant_draft":
        return None

    if edited_content:
        message.content = edited_content
    message.role = "assistant"
    db.commit()
    db.refresh(message)
    return message
