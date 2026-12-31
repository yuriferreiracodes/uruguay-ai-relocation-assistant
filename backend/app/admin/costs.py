"""Reads token usage and spend from the OpenAI organization Usage and Costs APIs.

Those endpoints need an *admin* key (sk-admin-...), which is different from the key the
app uses to call the model. It is only read on the server and never sent to the browser.
"""

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, cast

import httpx

from app.config import Settings
from app.schemas.admin import CostsReport, DailyUsage, UsageTotals

OPENAI_API = "https://api.openai.com/v1"
PAGE_SIZE = 31  # the most daily buckets the Usage API returns per page
MAX_PAGES = 5  # 90 days plus the month start fit in 4 pages; this only guards against a loop


class CostsUnavailableError(Exception):
    """The provider could not be read (bad admin key, network, unexpected payload)."""


@dataclass
class _DayUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    cached_input_tokens: int = 0
    requests: int = 0


def _midnight_timestamp(day: date) -> int:
    return int(datetime.combine(day, time.min, tzinfo=UTC).timestamp())


def _bucket_day(bucket: dict[str, Any]) -> date:
    return datetime.fromtimestamp(int(bucket["start_time"]), tz=UTC).date()


def _bucket_results(bucket: dict[str, Any]) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], bucket.get("results") or [])


def _usage_by_day(buckets: list[dict[str, Any]]) -> defaultdict[date, _DayUsage]:
    usage_by_day: defaultdict[date, _DayUsage] = defaultdict(_DayUsage)
    for bucket in buckets:
        usage = usage_by_day[_bucket_day(bucket)]
        for result in _bucket_results(bucket):
            usage.input_tokens += int(result.get("input_tokens") or 0)
            usage.output_tokens += int(result.get("output_tokens") or 0)
            usage.cached_input_tokens += int(result.get("input_cached_tokens") or 0)
            usage.requests += int(result.get("num_model_requests") or 0)
    return usage_by_day


def _cost_by_day(buckets: list[dict[str, Any]]) -> defaultdict[date, float]:
    cost_by_day: defaultdict[date, float] = defaultdict(float)
    for bucket in buckets:
        day = _bucket_day(bucket)
        for result in _bucket_results(bucket):
            amount = cast(dict[str, Any], result.get("amount") or {})
            cost_by_day[day] += float(amount.get("value") or 0)
    return cost_by_day


def _sum_totals(days: list[DailyUsage], cached_input_tokens: int) -> UsageTotals:
    input_tokens = sum(day.input_tokens for day in days)
    output_tokens = sum(day.output_tokens for day in days)
    total_tokens = input_tokens + output_tokens
    cost = sum(day.cost_usd for day in days)
    return UsageTotals(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_input_tokens=cached_input_tokens,
        requests=sum(day.requests for day in days),
        cost_usd=round(cost, 6),
        cost_per_1k_tokens_usd=round(cost / total_tokens * 1000, 6) if total_tokens else None,
    )


class CostsService:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http = http

    async def report(self, days: int = 30, today: date | None = None) -> CostsReport:
        settings = self._settings
        if not settings.openai_admin_key:
            return CostsReport(
                configured=False,
                provider="openai",
                model=settings.llm_model,
                period_days=days,
                budget_usd=settings.monthly_budget_usd,
            )
        try:
            return await self._build_report(days, today or datetime.now(UTC).date())
        except (KeyError, TypeError, ValueError) as exc:  # unexpected payload
            raise CostsUnavailableError(type(exc).__name__) from exc

    async def _build_report(self, days: int, today: date) -> CostsReport:
        period_start = today - timedelta(days=days - 1)
        month_start = today.replace(day=1)
        # One fetch covers both the chart period and month-to-date spend.
        params = self._query_params(min(period_start, month_start), today)
        usage_buckets, cost_buckets = await asyncio.gather(
            self._fetch_buckets("/organization/usage/completions", params),
            self._fetch_buckets("/organization/costs", params),
        )
        usage_by_day = _usage_by_day(usage_buckets)
        cost_by_day = _cost_by_day(cost_buckets)

        daily: list[DailyUsage] = []
        for offset in range(days):
            day = period_start + timedelta(days=offset)
            usage = usage_by_day[day]
            daily.append(
                DailyUsage(
                    date=day.isoformat(),
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    requests=usage.requests,
                    cost_usd=round(cost_by_day[day], 6),
                )
            )

        cached_input_tokens = sum(
            usage.cached_input_tokens for day, usage in usage_by_day.items() if day >= period_start
        )
        month_to_date = round(
            sum(cost for day, cost in cost_by_day.items() if day >= month_start), 6
        )
        budget = self._settings.monthly_budget_usd
        return CostsReport(
            configured=True,
            provider="openai",
            model=self._settings.llm_model,
            period_days=days,
            budget_usd=budget,
            month_to_date_usd=month_to_date,
            remaining_usd=round(budget - month_to_date, 6) if budget is not None else None,
            totals=_sum_totals(daily, cached_input_tokens),
            days=daily,
        )

    def _query_params(self, start: date, today: date) -> dict[str, Any]:
        params: dict[str, Any] = {
            "start_time": _midnight_timestamp(start),
            "end_time": _midnight_timestamp(today + timedelta(days=1)),
            "bucket_width": "1d",
            "limit": min(PAGE_SIZE, (today - start).days + 1),
        }
        if self._settings.openai_project_id:
            params["project_ids"] = [self._settings.openai_project_id]
        return params

    async def _fetch_buckets(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            if self._http is not None:
                return await self._fetch_all_pages(self._http, path, params)
            async with httpx.AsyncClient(timeout=15) as http:
                return await self._fetch_all_pages(http, path, params)
        except (httpx.HTTPError, ValueError) as exc:
            raise CostsUnavailableError(type(exc).__name__) from exc

    async def _fetch_all_pages(
        self, http: httpx.AsyncClient, path: str, params: dict[str, Any]
    ) -> list[dict[str, Any]]:
        url = f"{OPENAI_API}{path}"
        headers = {"Authorization": f"Bearer {self._settings.openai_admin_key}"}
        page_params = dict(params)
        buckets: list[dict[str, Any]] = []
        for _ in range(MAX_PAGES):
            response = await http.get(url, params=page_params, headers=headers)
            response.raise_for_status()
            body = cast(dict[str, Any], response.json())
            buckets.extend(cast(list[dict[str, Any]], body.get("data") or []))
            next_page = cast(str | None, body.get("next_page"))
            if not body.get("has_more") or not next_page:
                break
            page_params["page"] = next_page
        return buckets
