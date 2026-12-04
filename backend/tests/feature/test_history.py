import httpx
import pytest

from tests.conftest import FakeLLM, chat_body


async def test_history_trimmed_to_last_n(client: httpx.AsyncClient, llm: FakeLLM) -> None:
    history = [
        {"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"} for i in range(20)
    ]
    r = await client.post("/api/chat", json=chat_body(history=history))

    assert r.status_code == 200
    sent = llm.calls[0]["history"]
    assert [m.content for m in sent] == [f"m{i}" for i in range(14, 20)]  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    "history",
    [
        [{"role": "user", "content": "x"}] * 51,
        [{"role": "system", "content": "x"}],
    ],
    ids=["too-large", "invalid-role"],
)
async def test_invalid_history_rejected(
    client: httpx.AsyncClient, history: list[dict[str, str]]
) -> None:
    r = await client.post("/api/chat", json=chat_body(history=history))
    assert r.status_code == 422
