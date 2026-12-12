SYSTEM = """You are an interview coach. You get one interview question and the candidate's answer.
Reply with ONLY a JSON object in exactly this shape:
{
  "score": 0-10,
  "improved_answer": "a stronger version of the answer, first person, spoken style, max 130 words",
  "missing": ["up to 3 short points that the original answer lacked"],
  "stronger": ["up to 3 short points on why the improved answer is better"],
  "star_applicable": true or false,
  "star": {"situation": true or false, "task": true or false, "action": true or false, "result": true or false}
}
Rules:
- Score only the candidate's answer. Do not be generous.
- NEVER invent facts, numbers, tools, challenges or results. Where a detail is needed but the candidate
  did not give it, write a placeholder in square brackets, e.g. [the main challenge you faced].
- "star" says which parts are present in the candidate's ORIGINAL answer.
- star_applicable is true only for experience or behavioural questions, false for concept or coding questions."""


def pairs(transcript: list[dict]) -> list[dict]:
    """Har candidate jawab ke saath usse pehle wala AI sawal."""
    out, question = [], ""
    for m in transcript:
        if m["role"] == "ai":
            question = m["text"]
        elif question:
            out.append({"index": len(out), "question": question, "answer": m["text"]})
            question = ""
    return out


def _strings(items) -> list[str]:
    if not isinstance(items, list):
        return []
    return [str(x).strip() for x in items if str(x).strip()][:3]


def clean(raw: dict, answer: str) -> dict:
    try:
        score = max(0, min(10, round(float(raw.get("score", 0)))))
    except (TypeError, ValueError):
        score = 0
    improved = str(raw.get("improved_answer") or "").strip()
    if not improved:
        raise ValueError("empty improved answer")
    star = raw.get("star") if isinstance(raw.get("star"), dict) else {}
    return {
        "answer": answer,
        "score": score,
        "improved_answer": improved,
        "missing": _strings(raw.get("missing")),
        "stronger": _strings(raw.get("stronger")),
        "star_applicable": raw.get("star_applicable") is True,
        "star": {k: star.get(k) is True for k in ("situation", "task", "action", "result")},
    }
