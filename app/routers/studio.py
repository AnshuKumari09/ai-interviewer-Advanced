import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.db import supabase
from app.deps import get_current_user
from app.routers.interviews import _get
from app.services.llm import chat_json
from app.services.studio import SYSTEM, clean, pairs

router = APIRouter(prefix="/api/studio", tags=["studio"])
log = logging.getLogger("uvicorn.error")

TABLE = "answer_improvements"


class ImproveIn(BaseModel):
    answer: str | None = Field(default=None, max_length=3000)  # practice wala naya jawab


class SaveIn(BaseModel):
    answer: str = Field(max_length=3000)
    score: int = Field(ge=0, le=10)
    improved_answer: str = Field(max_length=4000)
    missing: list[str] = Field(max_length=3)
    stronger: list[str] = Field(max_length=3)
    star_applicable: bool
    star: dict[str, bool]


def _item(interview_id: str, index: int, uid: str) -> tuple[dict, dict]:
    row = _get(interview_id, uid)  # doosre user ka interview ho to 404
    items = pairs(row["transcript"] or [])
    if not 0 <= index < len(items):
        raise HTTPException(404, "Answer not found")
    return row, items[index]


@router.get("/{interview_id}")
def get_studio(interview_id: str, user=Depends(get_current_user)):
    row = _get(interview_id, user.id)
    try:
        saved = (
            supabase.table(TABLE).select("answer_index,data")
            .eq("user_id", user.id).eq("interview_id", interview_id).execute().data
        )
    except Exception:
        log.exception("could not read saved improvements (is the table created?)")
        saved = []
    by_index = {r["answer_index"]: r["data"] for r in saved}
    items = [{**p, "saved": by_index.get(p["index"])} for p in pairs(row["transcript"] or [])]
    return {"title": row["title"], "items": items}


@router.post("/{interview_id}/{index}")
def improve(interview_id: str, index: int, body: ImproveIn, user=Depends(get_current_user)):
    row, item = _item(interview_id, index, user.id)
    answer = (body.answer or "").strip() or item["answer"]
    role = (row.get("config") or {}).get("role") or "not specified"
    prompt = f"Target role: {role}\n\nQUESTION:\n{item['question']}\n\nCANDIDATE ANSWER:\n{answer}"
    try:
        return clean(chat_json(SYSTEM, prompt, temperature=0.3), answer)
    except Exception:
        log.exception("answer improvement failed")
        raise HTTPException(502, "AI is unavailable, please try again")


@router.put("/{interview_id}/{index}")
def save(interview_id: str, index: int, body: SaveIn, user=Depends(get_current_user)):
    _item(interview_id, index, user.id)
    try:
        supabase.table(TABLE).upsert(
            {"user_id": user.id, "interview_id": interview_id, "answer_index": index, "data": body.model_dump()}
        ).execute()
    except Exception:
        log.exception("saving improvement failed")
        raise HTTPException(502, "Could not save, please try again")
    return {"ok": True}
