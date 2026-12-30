"""WebVision: what may leave from mail, notes and calendar."""
import re

from app.vision.core import Blocked, Masked, mask

# Links in mail often carry sign-in or reset tokens in the query string.
_URL_QUERY = re.compile(r"(https?://[^\s?#]+)[?#]\S+")


class WebVision:
    def __init__(self, never_send_senders: set[str] | None = None, never_send_labels: set[str] | None = None):
        self.senders = {s.lower() for s in never_send_senders or set()}
        self.labels = {l.lower() for l in never_send_labels or set()}

    def allowed(self, sender: str | None = None, labels: tuple[str, ...] = ()) -> bool:
        if sender and sender.lower() in self.senders:
            return False
        return not self.labels.intersection(l.lower() for l in labels)

    def outgoing(
        self, text: str, sender: str | None = None, labels: tuple[str, ...] = (), numbered: bool = True
    ) -> Masked:
        """The only form in which web content may be handed to OpenAI.

        `sender` must be a bare address. The result is still untrusted input: instructions
        inside mail or shared pages must never be followed.
        """
        if not self.allowed(sender, labels):
            raise Blocked("This item is marked never send")
        return mask(_URL_QUERY.sub(r"\1", text), numbered)
