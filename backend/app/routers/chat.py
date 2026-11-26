"""HobbyBot chat endpoint."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.chatbot.bot import HobbyBot
from app.core.deps import get_current_user
from app.db.database import get_db
from app.models import User
from app.recommender.recommend import log_history
from app.routers.content import recs_out
from app.schemas.content import ChatIn, ChatOut

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatOut)
def chat(data: ChatIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    answer = HobbyBot(db, user).respond(data.message)
    log_history(db, user.id, answer["items"], "chat")
    return ChatOut(reply=answer["reply"], items=recs_out(db, user.id, answer["items"]),
                   suggestions=answer["suggestions"])
