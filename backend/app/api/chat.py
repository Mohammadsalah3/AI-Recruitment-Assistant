from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_hr_user
from app.api.rate_limit import CHAT_LIMIT, limit_by_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.chat import ChatRequest, ChatResponse
from app.services import chat_service
from app.services.chat_service import CandidateNotMatchedError
from app.services.llm_service import ChatError
from app.services.matching_service import JobNotFoundError

router = APIRouter()


@router.post("/chat", response_model=ChatResponse, dependencies=[Depends(limit_by_user(CHAT_LIMIT))])
async def chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_hr_user),
    db: AsyncSession = Depends(get_db),
) -> ChatResponse:
    try:
        answer = await chat_service.answer_question(
            db, payload.job_id, current_user.id, payload.candidate_id, payload.question
        )
    except JobNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except CandidateNotMatchedError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ChatError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return ChatResponse(answer=answer)
