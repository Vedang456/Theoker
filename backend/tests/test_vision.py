import pytest

from app.vision import Blocked, StreamRestorer, Vision, mask, restore
from app.vision.core import holds_secure_data
from app.webvision import WebVision

# Public or made-up test values only.
SAMPLES = {
    "CARD": "card 4111 1111 1111 1111 was charged",
    "EMAIL": "write to someone@example.com today",
    "PHONE": "call +91 98765 43210 now",
    "PAN": "PAN ABCDE1234F on file",
    "AADHAAR": "aadhaar 2345 6789 0124 noted",
    "PASSWORD": "password: hunter2",
    "OTP": "your OTP is 482913",
    "ACCOUNT": "account number 123456789012",
    "SECRET": "key sk-test1234567890abcdefgh",
    "HEXKEY": "key 0x" + "4f3c" * 16,
}

# All made up.
IN_CODE = [
    'API_KEY = "9fQ2kLm8Zx7Tq4Vb"',
    "JWT_SECRET=8d7f6a5s4d3f2g1h",
    "postgres://admin:Sup3rPass@db:5432/app",
    'mnemonic: "apple river stone cloud tiger lemon maple ocean piano violet candle window"',
    "AIza" + "B" * 35,
    "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.c2lnbmF0dXJlMTIz",
]


@pytest.mark.parametrize("text", IN_CODE)
def test_secrets_written_in_code_are_masked(text):
    masked = mask(text)

    assert masked.values and all(value not in masked.text for value in masked.values.values())


@pytest.mark.parametrize("text", [
    "token = response.json()", "password: str | None = None", "api_key = settings.OPENAI_API_KEY",
    'tokenType: "bearer"', "const secretName = getSecret(id);",
])
def test_ordinary_code_is_left_alone(text):
    assert not holds_secure_data(text)


@pytest.mark.parametrize("label,text", SAMPLES.items())
def test_masks_and_restores(label, text):
    masked = mask(text)

    assert f"[{label}_1]" in masked.text
    for value in masked.values.values():
        assert value not in masked.text
    assert restore(masked.text, masked.values) == text


def test_ordinary_text_is_unchanged():
    text = "Meeting on 2026-12-29 about 1234 5678 9012 3456 and the plan"

    assert mask(text).text == text


def test_embedding_input_has_no_numbers_in_placeholders():
    assert mask("a@example.com and b@example.com", numbered=False).text == "[EMAIL] and [EMAIL]"


def test_placeholder_split_across_stream_pieces():
    stream = StreamRestorer({"[CARD_1]": "4111"})

    out = stream.feed("paid with [CA") + stream.feed("RD_1] ok") + stream.flush()

    assert out == "paid with 4111 ok"


def test_never_send_folder(tmp_path):
    with pytest.raises(Blocked):
        Vision([tmp_path]).outgoing(tmp_path / "a.txt", "anything")


def test_web_never_send_and_link_tokens():
    vision = WebVision(never_send_labels={"Private"})

    with pytest.raises(Blocked):
        vision.outgoing("hello", labels=("private",))
    assert vision.outgoing("reset https://example.com/r?token=abc").text == "reset https://example.com/r"
