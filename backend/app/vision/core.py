"""
Masking core, shared by Vision and WebVision. See docs/Vision.md.

Detection is by pattern, so it catches common formats only. Anything that must never
leave belongs in a "never send" rule instead.
"""
import re
from dataclasses import dataclass


class Blocked(Exception):
    """Nothing may be sent."""


@dataclass(frozen=True)
class Masked:
    text: str
    values: dict[str, str]  # placeholder -> original; stays in memory, never sent


def _digits(value: str) -> str:
    return re.sub(r"\D", "", value)


def _luhn(value: str) -> bool:
    total = 0
    for i, char in enumerate(reversed(_digits(value))):
        n = int(char) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


# Verhoeff tables (Aadhaar check digit).
_D = [[(i + j) % 5 if i < 5 and j < 5 else
       5 + (i + j) % 5 if i < 5 else
       5 + (i - j) % 5 if j < 5 else
       (i - j) % 5 for j in range(10)] for i in range(10)]
_P = [list(range(10)), [1, 5, 7, 6, 2, 8, 3, 0, 9, 4]]
while len(_P) < 8:
    _P.append([_P[1][_P[-1][i]] for i in range(10)])


def _verhoeff(value: str) -> bool:
    check = 0
    for i, char in enumerate(reversed(_digits(value))):
        check = _D[check][_P[i % 8][int(char)]]
    return check == 0


# (label, pattern, validator). Group "v", when present, is the only part masked.
# Order matters: the earlier rule wins when two match the same text.
RULES = [
    ("SECRET", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S), None),
    ("SECRET", re.compile(r"\b(?:sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,}|secret_[A-Za-z0-9]{20,}|ntn_[A-Za-z0-9]{20,})"), None),
    ("SECRET", re.compile(r"\b(?:AIza[0-9A-Za-z_-]{35}|xox[abprs]-[A-Za-z0-9-]{10,}|eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})"), None),
    # Password inside a connection string: scheme://user:PASSWORD@host
    ("SECRET", re.compile(r"\b[a-z][a-z0-9+.-]{1,20}://[^\s/:@'\"]+:(?P<v>[^\s/@'\"]+)@", re.I), None),
    # A value with letters and digits assigned to a name that says it is secret.
    ("SECRET", re.compile(r"(?i)(?:api[_-]?key|secret|token|private[_-]?key|passw(?:or)?d|pwd|access[_-]?key)[\w-]{0,30}[\"']?\s*[:=]\s*[\"']?(?P<v>(?=[^\s\"',;(){}]*\d)(?=[^\s\"',;(){}]*[A-Za-z])[^\s\"',;(){}$<.]{8,})(?![\w(.\[])"), None),
    ("SECRET", re.compile(r"(?i)(?:mnemonic|seed[ _-]?phrase|recovery[ _-]?phrase)[\w-]{0,20}[\"']?\s*[:=]?\s*[\"']?(?P<v>(?:[a-z]{3,8} ){11,23}[a-z]{3,8})"), None),
    # 64 hex characters: a wallet private key, or a harmless hash. Masked either way.
    ("HEXKEY", re.compile(r"\b(?:0x)?[0-9a-fA-F]{64}\b"), None),
    ("PASSWORD", re.compile(r"(?i)\b(?:password|passwd|pwd|passcode)\b\s*(?:is\b|[:=])\s*(?P<v>\S+)"), None),
    ("OTP", re.compile(r"(?i)\b(?:otp|one[- ]time (?:code|password)|verification code)\b\D{0,20}?(?P<v>\b\d{4,8}\b)"), None),
    ("ACCOUNT", re.compile(r"(?i)\b(?:account|a/c)\b\s*(?:number|no\.?|#)?\s*(?:is\b|[:=])?\s*(?P<v>\b\d{9,18}\b)"), None),
    ("CARD", re.compile(r"\b\d(?:[ -]?\d){12,18}\b"), _luhn),
    ("AADHAAR", re.compile(r"\b[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}\b"), _verhoeff),
    ("PAN", re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), None),
    ("PASSPORT", re.compile(r"\b[A-PR-WY]\d{7}\b"), None),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b"), None),
    ("PHONE", re.compile(r"(?<![\w+])(?:\+\d{1,3}[ -]?)?[6-9]\d{4}[ -]?\d{5}(?!\w)"), None),
]


_PLACEHOLDER = re.compile(rf"\[(?:{'|'.join(sorted({label for label, _, _ in RULES}))})(?:_\d+)?\]")


def _find(text: str) -> list[tuple[int, int, str, tuple[int, int]]]:
    """Sensitive values as (start, end, label, whole match), not overlapping, in order."""
    # Placeholders are blanked so their own words and digits are not matched again.
    searched = _PLACEHOLDER.sub(lambda m: "\x00" * len(m.group()), text)
    found: list[tuple[int, int, str, tuple[int, int]]] = []
    for label, pattern, valid in RULES:
        for match in pattern.finditer(searched):
            start, end = match.span("v" if "v" in pattern.groupindex else 0)
            if "\x00" in searched[start:end] or (valid and not valid(searched[start:end])):
                continue
            if all(end <= s or start >= e for s, e, _, _ in found):
                found.append((start, end, label, match.span()))
    return sorted(found)


def protected_spans(text: str) -> list[tuple[int, int]]:
    """Stretches that must not be cut apart, or a value would no longer be recognised."""
    return [whole for _, _, _, whole in _find(text)]


# A file holding any of these is treated like an excluded one.
SECURE_LABELS = frozenset({"SECRET", "AADHAAR", "PAN", "PASSPORT"})


def holds_secure_data(text: str) -> bool:
    return any(label in SECURE_LABELS for _, _, label, _ in _find(text))


def mask(text: str, numbered: bool = True) -> Masked:
    """Replace sensitive values.

    numbered=True gives [CARD_1] so answers can be restored; False gives [CARD], so
    the same text always produces the same embedding input.
    """
    values: dict[str, str] = {}
    seen: dict[str, str] = {}
    counts: dict[str, int] = {}
    result = text
    # Masking one value can bring another into range of a keyword, so repeat.
    for _ in range(20):
        found = _find(result)
        if not found:
            return Masked(result, values)
        parts, last = [], 0
        for start, end, label, _ in found:
            original = result[start:end]
            if not numbered:
                placeholder = f"[{label}]"
            else:
                placeholder = seen.get(original)
                while placeholder is None:
                    counts[label] = counts.get(label, 0) + 1
                    candidate = f"[{label}_{counts[label]}]"
                    if candidate not in text:  # never reuse a label already in the text
                        placeholder = seen[original] = candidate
                        values[candidate] = original
            parts += [result[last:start], placeholder]
            last = end
        result = "".join(parts) + result[last:]
    raise Blocked("Sensitive text is still present after masking")


def restore(text: str, values: dict[str, str]) -> str:
    for placeholder, original in values.items():
        text = text.replace(placeholder, original)
    return text


class StreamRestorer:
    """Restore placeholders in a streamed answer, where one can arrive in pieces."""

    def __init__(self, values: dict[str, str]):
        self.values = values
        self.held = ""

    def feed(self, piece: str) -> str:
        text = restore(self.held + piece, self.values)
        start = text.rfind("[")
        if start != -1 and any(p.startswith(text[start:]) for p in self.values):
            self.held, text = text[start:], text[:start]
        else:
            self.held = ""
        return text

    def flush(self) -> str:
        text, self.held = self.held, ""
        return text
