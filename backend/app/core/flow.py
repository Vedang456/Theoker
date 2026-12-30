"""
What each part just did, for the Flow screen. Held in memory and gone on restart.

Only counts, names and already-masked text may be recorded here.
"""
from collections import deque
from datetime import datetime, timezone
from itertools import count

_events: deque[dict] = deque(maxlen=200)
_ids = count(1)


def record(module: str, title: str, detail: str = "", sent: str | None = None, source: str | None = None) -> None:
    _events.append({
        "id": next(_ids),
        "time": datetime.now(timezone.utc).isoformat(),
        "module": module,
        "source": source,  # where the data came from, for the arrow on screen
        "title": title,
        "detail": detail,
        "sent": sent[:600] if sent else None,
    })


def events(after: int = 0) -> list[dict]:
    return [e for e in _events if e["id"] > after]
