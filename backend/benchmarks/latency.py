"""Measures what the user waits for, against a running API. See "Benchmark" in the README.

It works with the versions before and after streaming, so two branches can be compared. It
calls the real LLM and the real OpenAI usage API: run it by hand, never in CI.
"""

import argparse
import asyncio
import math
import time
from collections import defaultdict

import httpx

# One question per official subject, from the largest context to none.
QUESTIONS = {
    "residency": "What documents do I need to apply for legal residency in Uruguay?",
    "nationality": "My grandfather was Uruguayan. Can I get nationality?",
    "general": "What is daily life in Uruguay like?",
    "taxes": "How do I become a tax resident in Uruguay?",
    "documents": "How do I get my first cédula?",
    "citizenship": "How many years until I can get legal citizenship?",
    "immigration": "How do I get the digital nomad visa?",
}
REPEATED = ("residency", "nationality", "general")
PERIODS = (7, 30, 90)

Samples = defaultdict[str, list[float]]


def percentile(values: list[float], share: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(share * len(ordered)) - 1)]


def print_samples(samples: Samples) -> None:
    for name, values in samples.items():
        p50, p95, p99 = (percentile(values, share) for share in (0.5, 0.95, 0.99))
        print(f"{name:34} P50 {p50:7.3f}s  P95 {p95:7.3f}s  P99 {p99:7.3f}s  n={len(values)}")


async def ask(http: httpx.AsyncClient, question: str) -> tuple[float, float]:
    """Seconds until the first text of the answer can be shown, and until its end."""
    start = time.perf_counter()
    first_text = None
    async with http.stream(
        "POST", "/api/chat", json={"language": "en", "message": question}
    ) as response:
        response.raise_for_status()
        streams = "ndjson" in response.headers["content-type"]
        async for line in response.aiter_lines():
            if first_text is None and '"type":"text"' in line:
                first_text = time.perf_counter() - start
    end = time.perf_counter() - start
    return (first_text if streams and first_text else end), end


async def chat(http: httpx.AsyncClient, samples: Samples, rounds: int) -> None:
    slots = asyncio.Semaphore(4)

    async def measure(subject: str, first_time: bool = False) -> None:
        async with slots:
            first_text, end = await ask(http, QUESTIONS[subject])
        if first_time:
            samples["chat, subject's first question"].append(first_text)
        else:
            samples["chat, first text"].append(first_text)
            samples["chat, whole answer"].append(end)

    # Right after the API starts, its official pages may not be downloaded yet.
    await asyncio.gather(*(measure(subject, first_time=True) for subject in QUESTIONS))
    await asyncio.gather(*(measure(subject) for _ in range(rounds) for subject in REPEATED))


async def read_costs(
    http: httpx.AsyncClient, samples: Samples, name: str, params: dict[str, str | int]
) -> None:
    start = time.perf_counter()
    response = await http.get("/api/admin/costs", params=params)
    name = name if response.is_success else f"{name} (failed)"
    samples[name].append(time.perf_counter() - start)


async def admin(http: httpx.AsyncClient, samples: Samples, rounds: int) -> None:
    login = await http.post(
        "/api/admin/login", json={"email": "admin@localhost", "password": "admin"}
    )
    login.raise_for_status()
    for _ in range(rounds):  # refresh: as if nobody had opened the panel in the last minutes
        await read_costs(http, samples, "admin, open 90 days", {"days": 90, "refresh": "true"})
        await asyncio.sleep(4)
    for number in range(rounds * len(PERIODS)):
        period = PERIODS[number % len(PERIODS)]
        await read_costs(http, samples, "admin, change the period", {"days": period})
        await asyncio.sleep(0.5)  # as a person clicking


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=["chat", "admin"])
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--rounds", type=int, default=7, help="3 measurements each")
    options = parser.parse_args()
    samples: Samples = defaultdict(list)
    async with httpx.AsyncClient(base_url=options.url, timeout=60) as http:
        await (chat if options.part == "chat" else admin)(http, samples, options.rounds)
    print_samples(samples)


if __name__ == "__main__":
    asyncio.run(main())
