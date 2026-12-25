
import json
import logging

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

from backend.app.database import SessionLocal
from backend.app.agent import run_agent


router = APIRouter(
    prefix="/api",
    tags=["Genie Chat"]
)

logger = logging.getLogger(__name__)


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
import time

from backend.app.chat_memory import load_state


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
    