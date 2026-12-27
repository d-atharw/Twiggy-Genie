
import asyncio
import json
import logging
import time
from weakref import WeakValueDictionary

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials

from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.app.auth import (
    bearer_scheme,
    authenticate_token,
    unauthorized
)

from sqlalchemy import update
from backend.app.database import SessionLocal
from backend.app.agent import run_agent
from backend.app.cart import lock_user
from backend.app.models import ChatState, OrderConfirmation
from backend.app.chat_memory import load_state


router = APIRouter(
    prefix="/api",
    tags=["Genie Chat"]
)

logger = logging.getLogger(__name__)

# Render runs one worker. Serialize chat streams and resets for the same user
# so an in-flight response cannot restore the history after a successful reset.
# Weak values disappear once no request holds a lock, avoiding an unbounded map.
_chat_locks = WeakValueDictionary()


def chat_lock(user_id: str):
    lock = _chat_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        _chat_locks[user_id] = lock
    return lock


def reset_chat_state(token: str):
    """Reset only the authenticated user's conversation and checkout previews."""
    with SessionLocal.begin() as db:
        user = authenticate_token(token, db)
        lock_user(db, user)
        state = db.get(ChatState, user.id)
        if state is not None:
            state.history = []
            state.pending_preview = None

        # Revoke unused confirmations for this user, including any second-stage
        # high-value confirmation. This is intentional: start checkout again
        # from a fresh preview, regardless of which MCP client issued the old one.
        db.execute(
            update(OrderConfirmation)
            .where(
                OrderConfirmation.user_id == user.id,
                OrderConfirmation.consumed.is_(False),
            )
            .values(consumed=True)
        )
        # No cart, order, profile or other-user rows are changed.
    return {"history": [], "preview": None}


class ChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=2000
    )


def load_profile(token):
    with SessionLocal() as db:
        user = authenticate_token(token, db)

        return {
            "id": user.id,
            "city": user.city,
            "diet": user.diet,
            "allergens": user.allergens,
            "budget": user.budget
        }


@router.post("/chat")
async def chat(
    request: ChatRequest,
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    )
):
    if credentials is None:
        raise unauthorized()

    token = credentials.credentials

    profile = await run_in_threadpool(
        load_profile, token
    )

    async def generate_events():

        try:
            async with chat_lock(profile["id"]):
                async for event in run_agent(
                    token,
                    profile,
                    request.message
                ):
                    yield (
                        "data: "
                        + json.dumps(
                            event,
                            ensure_ascii=False
                        )
                        + "\n\n"
                    )

        except Exception as error:

            logger.warning(
                "Genie request failed: %s",
                type(error).__name__
            )

            yield "data: " + json.dumps({
                "type": "error",
                "message": (
                    "Genie encountered an error. "
                    f"Error type: {type(error).__name__}"
                )
            }) + "\n\n"

    return StreamingResponse(
        generate_events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@router.get("/chat/state")
async def chat_state(
    credentials: HTTPAuthorizationCredentials | None = Depends(
        bearer_scheme
    )
):
    if credentials is None:
        raise unauthorized()

    profile = await run_in_threadpool(
        load_profile,
        credentials.credentials
    )

    history, pending = await run_in_threadpool(
        load_state,
        profile["id"]
    )

    preview = None

    if pending and pending["expires_at"] > time.time():
        preview = {
            "cart": pending["cart"],
            "expires_at": pending["expires_at"]
        }

    return {
        "history": history,
        "preview": preview
    }


@router.post("/chat/reset")
async def reset_chat(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)
):
    if credentials is None:
        raise unauthorized()

    token = credentials.credentials
    profile = await run_in_threadpool(load_profile, token)
    async with chat_lock(profile["id"]):
        return await run_in_threadpool(reset_chat_state, token)
