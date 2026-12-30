"""Read when asked. Any change needs confirmation. Not connected yet."""
from app.webwatchdog.base import Changes, Connector


class CalendarConnector(Connector):
    source = "calendar"

    async def changes(self, cursor: str | None) -> Changes:
        raise NotImplementedError("calendar is not connected yet")

    async def fetch(self, external_id: str) -> str:
        raise NotImplementedError("calendar is not connected yet")
