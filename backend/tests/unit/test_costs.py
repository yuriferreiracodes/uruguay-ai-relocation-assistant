from datetime import date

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


async def test_long_period_asks_for_pages_the_api_accepts(admin_env: None) -> None:
    calls: list[httpx.Request] = []
    http = httpx.AsyncClient(transport=openai_mock(calls))
    report = await CostsService(get_settings(), http).report(days=90, today=TODAY)

    assert len(report.days) == 90
    assert {c.url.params["limit"] for c in calls} == {"31"}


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

    assert [call.url.params["project_ids"] for call in calls] == ["proj_test", "proj_test"]
    assert report.totals is not None
    assert report.totals.cost_per_1k_tokens_usd is None
    assert report.month_to_date_usd == 0
    assert report.remaining_usd is None
