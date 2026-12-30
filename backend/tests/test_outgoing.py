"""Nothing sensitive may reach OpenAI. No test here touches the network."""
import asyncio
import json
from pathlib import Path

import httpx
import pytest

from app.core.config import settings
from app.services import embeddings, llm
from app.services.forge.chunk import chunk_text
from app.services.orion import keyword_terms
from app.vision import mask

CARD = "4111 1111 1111 1111"  # public test number
EMAIL = "someone@example.com"


@pytest.fixture
def sent(monkeypatch):
    """Capture what would go to OpenAI and answer with a stand-in."""
    bodies: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(request.content.decode())
        body = json.loads(request.content)
        if "input" in body:
            data = [{"index": i, "embedding": [0.0]} for i in range(len(body["input"]))]
            return httpx.Response(200, json={"data": data})
        if body.get("stream"):
            pieces = ["paid by [CA", "RD_1] ok"]
            lines = [f"data: {json.dumps({'choices': [{'delta': {'content': p}}]})}" for p in pieces]
            return httpx.Response(200, text="\n\n".join(lines + ["data: [DONE]"]))
        return httpx.Response(200, json={"choices": [{"message": {"content": "paid by [CARD_1]"}}]})

    real = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw)
    )
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(settings, "LLM_API_KEY", "test-key")
    return bodies


def test_embeddings_are_masked(sent):
    asyncio.run(embeddings.embed_texts([f"card {CARD} of {EMAIL}"]))

    assert CARD not in sent[0] and EMAIL not in sent[0]


def test_chat_is_masked_and_answer_restored(sent):
    answer = asyncio.run(llm.chat_completion(f"card {CARD}"))

    assert CARD not in sent[0]
    assert answer == f"paid by {CARD}"


def test_streamed_answer_is_restored(sent):
    async def run():
        return "".join([p async for p in llm.chat_completion_stream(f"card {CARD}")])

    assert asyncio.run(run()) == f"paid by {CARD} ok"
    assert CARD not in sent[0]


def test_only_two_modules_reach_openai():
    app = Path(__file__).parents[1] / "app"
    callers = {
        str(p.relative_to(app))
        for p in app.rglob("*.py")
        if any(s in p.read_text() for s in ("/chat/completions", "}/embeddings", "api.openai.com"))
    }

    assert callers == {"services/llm.py", "services/embeddings.py", "core/config.py"}


@pytest.mark.parametrize("secret", [f"card {CARD} end", "account number 123456789012 end"])
def test_chunking_never_splits_a_value(secret):
    for before in range(0, 14):
        text = " ".join(["word"] * before + [secret] + ["word"] * 20)
        for chunk in chunk_text(text, chunk_size=10, overlap=3):
            sent_text = mask(chunk, numbered=False).text
            assert not any(part in sent_text.split() for part in ("4111", "1111", "123456789012"))


def test_masking_a_keyword_next_to_numbers_does_not_block():
    masked = mask("OTP 482913 sent in 2026 for 5000", numbered=False)

    assert "482913" not in masked.text


def test_keyword_terms_drop_question_words():
    assert keyword_terms("What is Kafka?") == ["kafka"]
