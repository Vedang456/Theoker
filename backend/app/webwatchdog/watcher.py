"""Load one web item, only when needed and only after the user says yes."""
from app.vision.core import Blocked, Masked
from app.webvision import WebVision
from app.webwatchdog.base import Connector, WebEntry


class ApprovalRequired(Exception):
    def __init__(self, entry: WebEntry):
        self.entry = entry
        super().__init__(f"Load '{entry.title}' from {entry.source}?")


class WebWatchdog:
    def __init__(self, connectors: list[Connector], vision: WebVision):
        self.connectors = {c.source: c for c in connectors}
        self.vision = vision

    async def load(self, entry: WebEntry, approved: bool = False) -> tuple[str, Masked]:
        """Return (original text, which stays local; masked text, which may be sent)."""
        if not approved:
            raise ApprovalRequired(entry)
        if not self.vision.allowed(entry.sender, entry.labels):
            raise Blocked("This item is marked never send")
        text = await self.connectors[entry.source].fetch(entry.external_id)
        return text, self.vision.outgoing(text, entry.sender, entry.labels, numbered=False)
