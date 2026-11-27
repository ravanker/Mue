"""Pure parsing: never changes application data."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta


@dataclass
class Intent:
    action: str
    title: str = ""
    day: str | None = None
    clock: str | None = None
    minutes: int = 25
    category: str = "Personal"
    missing: list = field(default_factory=list)


def parse(text, today=None):
    today = today or date.today()
    t = re.sub(r"^(mue|мью|мю)\b[ ,]*", "", text.strip(), flags=re.IGNORECASE)
    low = t.lower()
    if any(w in low for w in ("фокус", "focus")):
        m = re.search(r"\d+", low)
        minutes = int(m[0]) if m else 25
        return Intent("focus", minutes=max(1, min(180, minutes)))
    for word, tab in [
        ("календар", 1),
        ("calendar", 1),
        ("привычк", 2),
        ("habits", 2),
        ("заметк", 3),
        ("notes", 3),
        ("главн", 0),
    ]:
        if low.startswith(("открой", "open")) and word in low:
            return Intent("navigate", minutes=tab)
    day = None
    for word, offset in [
        ("послезавтра", 2),
        ("завтра", 1),
        ("сегодня", 0),
        ("tomorrow", 1),
        ("today", 0),
    ]:
        if word in low:
            day = (today + timedelta(days=offset)).isoformat()
            t = re.sub(word, "", t, flags=re.IGNORECASE)
            break
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})(?:[./](\d{4}))?\b", t)
    if m:
        try:
            day = date(int(m[3] or today.year), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            day = None
        t = t.replace(m[0], "")
    m = re.search(r"\b(?:в|at)\s+(\d{1,2})(?::(\d{2}))?\b", t, flags=re.IGNORECASE)
    clock = None
    if m:
        try:
            clock = datetime.strptime(
                f"{int(m[1]):02}:{int(m[2] or 0):02}", "%H:%M"
            ).strftime("%H:%M")
        except ValueError:
            pass
        t = t.replace(m[0], "")
    if any(w in low for w in ("что у меня", "расписание", "what is", "schedule")):
        return Intent("query", day=day or today.isoformat())
    action = "unknown"
    if low.startswith(("перенеси", "move")):
        action = "move"
    elif low.startswith(("отметь", "mark", "заверши", "complete")):
        action = "complete"
    elif re.search(r"(добавь|создай|add|create).*?(задач|task)", low):
        action = "task"
    elif low.startswith(
        ("запиши", "добавь событ", "создай событ", "add event", "create event")
    ):
        action = "event"
    title = re.sub(
        r"^(?:добавь|создай|запиши|перенеси|отметь|заверши|add|create|move|mark|complete)\s*(?:задачу|событие|привычку|task|event|habit)?\s*",
        "",
        t,
        flags=re.IGNORECASE,
    )
    title = re.sub(r"\b(?:на|to)\s*$", "", title).strip(" ,.")
    category = (
        "Health"
        if any(w in low for w in ("трениров", "спорт", "йога", "врач", "workout"))
        else "Personal"
    )
    missing = []
    if action in ("event", "move"):
        if not day:
            missing.append("дата")
        if not clock:
            missing.append("время")
    if action in ("event", "move", "task", "complete") and not title:
        missing.append("название")
    return Intent(action, title, day, clock, category=category, missing=missing)
