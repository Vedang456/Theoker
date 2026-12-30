"""Requests of the Watchdog routes."""
from pydantic import BaseModel


class FileRequest(BaseModel):
    path: str


class SuggestRequest(BaseModel):
    question: str


class LoadRequest(FileRequest):
    approved: bool = False


class IndexRequest(BaseModel):
    include_code: bool = False


class FoldersRequest(BaseModel):
    watch: list[str]
    never_send: list[str] = []


class MoveRequest(FileRequest):
    folder: str  # where to put it; the name stays


class RenameRequest(FileRequest):
    name: str  # the new name; the folder and the file type stay
