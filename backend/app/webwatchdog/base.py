"""What every web connector provides."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class WebEntry:
    """Level 1: enough to find an item, without its content."""

    source: str
    external_id: str
    title: str
    modified: datetime
    sender: str | None = None
    labels: tuple[str, ...] = ()
    link: str | None = None  # used for citations; not sent to OpenAI


@dataclass(frozen=True)
class Changes:
    updated: list[WebEntry]
    deleted: list[str]
    cursor: str  # where to continue from next time


class Connector(ABC):
    source: str

    @abstractmethod
    async def changes(self, cursor: str | None) -> Changes:
        """What is new, changed or deleted since `cursor` (None: from the start)."""

    @abstractmethod
    async def fetch(self, external_id: str) -> str:
        """Level 2: the content of one item."""
