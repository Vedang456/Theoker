"""Read-only, one account. Not connected yet."""
from app.webwatchdog.base import Changes, Connector


class GmailConnector(Connector):
    source = "gmail"

    async def changes(self, cursor: str | None) -> Changes:
        raise NotImplementedError("gmail is not connected yet")

    async def fetch(self, external_id: str) -> str:
        raise NotImplementedError("gmail is not connected yet")
