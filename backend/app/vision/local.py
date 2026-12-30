"""Vision: what may leave from local files."""
from pathlib import Path

from app.vision.core import Blocked, Masked, mask


class Vision:
    def __init__(self, never_send: list[Path] | None = None):
        self.never_send = [p.expanduser().resolve() for p in never_send or []]

    def allowed(self, path: Path) -> bool:
        resolved = path.expanduser().resolve()
        return not any(resolved.is_relative_to(root) for root in self.never_send)

    def outgoing(self, path: Path, text: str, numbered: bool = True) -> Masked:
        """The only form in which a file's text may be handed to OpenAI."""
        if not self.allowed(path):
            raise Blocked(f"{path.name} is marked never send")
        return mask(text, numbered)
