
from backend.app.database import SessionLocal
from backend.app.models import ChatState


def load_state(user_id: str):
    with SessionLocal() as db:
        state = db.get(ChatState, user_id)

        if state is None:
            return [], None

        return state.history or [], state.pending_preview


def save_state(
    user_id: str,
    history: list,
    pending_preview: dict | None
):
    with SessionLocal.begin() as db:
        state = db.get(ChatState, user_id)

        if state is None:
            state = ChatState(user_id=user_id)
            db.add(state)

        state.history = history[-16:]
        state.pending_preview = pending_preview
