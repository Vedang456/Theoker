"""P1. Reads only the page or database shared with the integration. Not connected yet."""
from app.webwatchdog.base import Changes, Connector


class NotionConnector(Connector):
    source = "notion"

    async def changes(self, cursor: str | None) -> Changes:
        raise NotImplementedError("notion is not connected yet")

    async def fetch(self, external_id: str) -> str:
        raise NotImplementedError("notion is not connected yet")
