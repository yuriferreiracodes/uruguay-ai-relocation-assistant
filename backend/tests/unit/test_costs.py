import asyncio
from datetime import date, timedelta

import httpx
import pytest

from app.admin.costs import CostsService, CostsUnavailableError
from app.config import get_settings
from tests.conftest import TODAY, openai_mock, ts


async def test_report_aggregates_usage_and_costs(admin_env: None) -> None:
    calls: list[httpx.Request] = []
    http = httpx.AsyncClient(transport=openai_mock(calls))
    report = await CostsService(get_settings(), http).report(today=TODAY)

    assert report.configured is True
    assert len(report.days) == 30
    assert (report.days[0].date, report.days[-1].date) == ("2026-10-09", "2026-11-07")
    nov6 = next(d for d in report.days if d.date == "2026-11-06")
    assert (nov6.input_tokens, nov6.output_tokens, nov6.requests, nov6.cost_usd) == (
        3000,
        400,
        2,
        0.5,
    )
    assert report.totals is not None
    assert report.totals.input_tokens == 4000
    assert report.totals.output_tokens == 1000
    assert report.totals.cached_input_tokens == 100
    assert report.totals.cost_usd == 0.75
    assert report.totals.cost_per_1k_tokens_usd == 0.15
    # Month to date only counts November.
    assert report.month_to_date_usd == 0.5
    assert report.remaining_usd == 9.5
    # The admin key goes to OpenAI, on both endpoints.
    assert {c.url.path for c in calls} == {
        "/v1/organization/usage/completions",
        "/v1/organization/costs",
    }
    assert all(c.headers["authorization"] == "Bearer sk-admin-test" for c in calls)


async def test_not_configured_without_admin_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("OPENAI_ADMIN_KEY", raising=False)
    get_settings.cache_clear()
    report = await CostsService(get_settings()).report(today=TODAY)
    assert report.configured is False
    assert report.days == []


async def test_short_period_only_counts_its_days(admin_env: None) -> None:
    http = httpx.AsyncClient(transport=openai_mock([]))
    report = await CostsService(get_settings(), http).report(days=7, today=TODAY)

    assert report.period_days == 7
    assert (report.days[0].date, report.days[-1].date) == ("2026-11-01", "2026-11-07")
    assert report.totals is not None
    # Oct 20 is outside the 7 days; month to date still counts all of November.
    assert (report.totals.input_tokens, report.totals.cost_usd) == (3000, 0.5)
    assert report.month_to_date_usd == 0.5


async def test_long_period_needs_few_requests(admin_env: None) -> None:
    """The Costs API soon answers 429, so its 90 days must come in one request."""
    calls: list[httpx.Request] = []
    http = httpx.AsyncClient(transport=openai_mock(calls))
    report = await CostsService(get_settings(), http).report(days=90, today=TODAY)

    assert len(report.days) == 90
    costs = [c.url.params for c in calls if c.url.path.endswith("/costs")]
    usage = sorted(
        (c.url.params for c in calls if c.url.path.endswith("/completions")),
        key=lambda params: params["start_time"],
    )
    assert [params["limit"] for params in costs] == ["180"]
    assert [params["limit"] for params in usage] == ["31"] * 3
    # The usage requests cover the 90 days, with no gap and no day counted twice.
    assert usage[0]["start_time"] == costs[0]["start_time"]
    assert usage[-1]["end_time"] == costs[0]["end_time"]
    assert [p["end_time"] for p in usage[:-1]] == [p["start_time"] for p in usage[1:]]


async def test_the_provider_is_read_in_parallel(admin_env: None) -> None:
    """No request may wait for another: each one only answers when all have arrived."""
    everyone_arrived = asyncio.Barrier(4)

    async def handler(_: httpx.Request) -> httpx.Response:
        await everyone_arrived.wait()
        return httpx.Response(200, json={"data": [], "has_more": False})

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    async with asyncio.timeout(2):
        await CostsService(get_settings(), http).report(days=90, today=TODAY)


async def test_changing_the_period_does_not_read_the_provider_again(admin_env: None) -> None:
    calls: list[httpx.Request] = []
    service = CostsService(get_settings(), httpx.AsyncClient(transport=openai_mock(calls)))
    first = await service.report(days=30, today=TODAY)
    calls.clear()

    assert (await service.report(days=7, today=TODAY)).period_days == 7
    assert (await service.report(days=90, today=TODAY)).period_days == 90
    assert await service.report(days=30, today=TODAY) == first
    assert calls == []


async def test_simultaneous_requests_share_one_read(admin_env: None) -> None:
    calls: list[httpx.Request] = []
    service = CostsService(get_settings(), httpx.AsyncClient(transport=openai_mock(calls)))
    await asyncio.gather(*(service.report(days=days, today=TODAY) for days in (7, 30, 90, 30)))
    assert sum(c.url.path.endswith("/costs") for c in calls) == 1


async def test_reads_again_on_refresh_on_a_new_day_and_when_old(
    admin_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[httpx.Request] = []
    service = CostsService(get_settings(), httpx.AsyncClient(transport=openai_mock(calls)))

    async def reads_provider(today: date = TODAY, refresh: bool = False) -> bool:
        calls.clear()
        await service.report(today=today, refresh=refresh)
        return bool(calls)

    assert await reads_provider()
    assert not await reads_provider()
    assert await reads_provider(refresh=True)
    assert await reads_provider(today=TODAY + timedelta(days=1))
    monkeypatch.setattr("app.admin.costs.CACHE_SECONDS", 0)
    assert await reads_provider(today=TODAY + timedelta(days=1))


async def test_provider_failure_shows_the_last_data(admin_env: None) -> None:
    status = 200

    def handler(request: httpx.Request) -> httpx.Response:
        return openai_mock([], status).handler(request)  # type: ignore[return-value]

    service = CostsService(
        get_settings(), httpx.AsyncClient(transport=httpx.MockTransport(handler))
    )
    first = await service.report(today=TODAY)
    status = 429
    after = await service.report(today=TODAY, refresh=True)

    assert not first.stale and after.stale
    assert (after.totals, after.updated_at) == (first.totals, first.updated_at)


async def test_unexpected_payload_is_a_provider_error(admin_env: None) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"data": [{"results": []}], "has_more": False})

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    with pytest.raises(CostsUnavailableError):
        await CostsService(get_settings(), http).report(today=TODAY)


async def test_follows_every_page_of_results(admin_env: None) -> None:
    pages_requested: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/costs"):
            return httpx.Response(200, json={"data": [], "has_more": False, "next_page": None})
        if int(request.url.params["end_time"]) <= ts(TODAY):
            return httpx.Response(200, json={"data": [], "has_more": False})  # older days
        page = request.url.params.get("page")
        pages_requested.append(page)
        day = date(2026, 11, 6) if page is None else date(2026, 11, 7)
        bucket = {"start_time": ts(day), "results": [{"input_tokens": 10}]}
        has_more = page is None
        next_page = "page-2" if has_more else None
        return httpx.Response(
            200, json={"data": [bucket], "has_more": has_more, "next_page": next_page}
        )

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    report = await CostsService(get_settings(), http).report(days=7, today=TODAY)

    assert pages_requested == [None, "page-2"]
    assert report.totals is not None
    assert report.totals.input_tokens == 20


async def test_project_filter_and_no_usage(
    admin_env: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OPENAI_PROJECT_ID", "proj_test")
    monkeypatch.delenv("MONTHLY_BUDGET_USD")
    get_settings.cache_clear()
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"data": [], "has_more": False, "next_page": None})

    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    report = await CostsService(get_settings(), http).report(days=7, today=TODAY)

    assert [call.url.params["project_ids"] for call in calls] == ["proj_test"] * 4
    assert report.totals is not None
    assert report.totals.cost_per_1k_tokens_usd is None
    assert report.month_to_date_usd == 0
    assert report.remaining_usd is None
