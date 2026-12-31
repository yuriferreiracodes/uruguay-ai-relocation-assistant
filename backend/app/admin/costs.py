"""Reads token usage and spend from the OpenAI organization Usage and Costs APIs.

Those endpoints need an *admin* key (sk-admin-...), which is different from the key the
app uses to call the model. It is only read on the server and never sent to the browser.

These APIs are slow (about 0.7 s per page) and soon answer 429, so the service keeps the last
data it read in memory and builds the report of any period from it.
"""

import asyncio
import logging
import time as clock
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, cast

import httpx

from app.config import Settings
from app.http import new_http_client
from app.schemas.admin import CostsReport, DailyUsage, UsageTotals

OPENAI_API = "https://api.openai.com/v1"
MAX_DAYS = 90  # the longest period of the panel. It always includes the current month.
USAGE_PAGE_SIZE = 31  # the most daily buckets each API returns per page
COSTS_PAGE_SIZE = 180
MAX_PAGES = 5  # every request below fits in 1 page; this only guards against a loop
CACHE_SECONDS = 5 * 60  # the provider's own data lags a few minutes too

logger = logging.getLogger(__name__)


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


def _usage_by_day(buckets: list[dict[str, Any]]) -> dict[date, _DayUsage]:
    usage_by_day: defaultdict[date, _DayUsage] = defaultdict(_DayUsage)
    for bucket in buckets:
        usage = usage_by_day[_bucket_day(bucket)]
        for result in _bucket_results(bucket):
            usage.input_tokens += int(result.get("input_tokens") or 0)
            usage.output_tokens += int(result.get("output_tokens") or 0)
            usage.cached_input_tokens += int(result.get("input_cached_tokens") or 0)
            usage.requests += int(result.get("num_model_requests") or 0)
    return usage_by_day


def _cost_by_day(buckets: list[dict[str, Any]]) -> dict[date, float]:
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


@dataclass(frozen=True)
class _Snapshot:
    """What the provider said about the last MAX_DAYS days."""

    today: date
    usage_by_day: dict[date, _DayUsage]
    cost_by_day: dict[date, float]
    updated_at: datetime
    loaded_at: float  # time.monotonic() value, only used to expire the cache


class CostsService:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http = http or new_http_client(timeout=15)
        self._snapshot: _Snapshot | None = None
        self._loading = asyncio.Lock()

    async def aclose(self) -> None:
        await self._http.aclose()

    async def report(
        self, days: int = 30, today: date | None = None, refresh: bool = False
    ) -> CostsReport:
        """The report of the last `days` days. `refresh` reads the provider again."""
        settings = self._settings
        if not settings.openai_admin_key:
            return CostsReport(
                configured=False,
                provider="openai",
                model=settings.llm_model,
                period_days=days,
                budget_usd=settings.monthly_budget_usd,
            )
        today = today or datetime.now(UTC).date()
        asked_at = clock.monotonic()
        stale = False
        if refresh or not self._is_fresh(today):
            async with self._loading:
                # Another request may have loaded it while this one waited for its turn.
                loaded_meanwhile = self._snapshot and self._snapshot.loaded_at >= asked_at
                if not loaded_meanwhile:
                    stale = not await self._load(today)
        if self._snapshot is None:
            raise CostsUnavailableError("no data")
        return self._build_report(self._snapshot, days, today, stale)

    def _is_fresh(self, today: date) -> bool:
        snapshot = self._snapshot
        return (
            snapshot is not None
            and snapshot.today == today
            and clock.monotonic() - snapshot.loaded_at < CACHE_SECONDS
        )

    async def _load(self, today: date) -> bool:
        """Read the provider. If it fails, keep the last data (if any) and return False."""
        start = today - timedelta(days=MAX_DAYS - 1)
        windows = [
            (day, min(day + timedelta(days=USAGE_PAGE_SIZE - 1), today))
            for day in (start + timedelta(days=n) for n in range(0, MAX_DAYS, USAGE_PAGE_SIZE))
        ]
        try:
            # The Usage API needs several pages: ask for all at once, not one after the other.
            cost_buckets, *usage_buckets = await asyncio.gather(
                self._fetch_buckets("/organization/costs", start, today, COSTS_PAGE_SIZE),
                *(
                    self._fetch_buckets("/organization/usage/completions", *w, USAGE_PAGE_SIZE)
                    for w in windows
                ),
            )
            self._snapshot = _Snapshot(
                today=today,
                usage_by_day=_usage_by_day([b for buckets in usage_buckets for b in buckets]),
                cost_by_day=_cost_by_day(cost_buckets),
                updated_at=datetime.now(UTC),
                loaded_at=clock.monotonic(),
            )
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            if self._snapshot is None:
                raise CostsUnavailableError(type(exc).__name__) from exc
            logger.warning("costs not updated, using the last data: %s", type(exc).__name__)
            return False
        return True

    def _build_report(
        self, snapshot: _Snapshot, days: int, today: date, stale: bool
    ) -> CostsReport:
        usage_by_day, cost_by_day = snapshot.usage_by_day, snapshot.cost_by_day
        period_start = today - timedelta(days=days - 1)
        month_start = today.replace(day=1)

        daily: list[DailyUsage] = []
        for offset in range(days):
            day = period_start + timedelta(days=offset)
            usage = usage_by_day.get(day, _DayUsage())
            daily.append(
                DailyUsage(
                    date=day.isoformat(),
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    requests=usage.requests,
                    cost_usd=round(cost_by_day.get(day, 0), 6),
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
            updated_at=snapshot.updated_at,
            stale=stale,
        )

    async def _fetch_buckets(
        self, path: str, start: date, end: date, page_size: int
    ) -> list[dict[str, Any]]:
        """The daily buckets from start to end, both included."""
        params: dict[str, Any] = {
            "start_time": _midnight_timestamp(start),
            "end_time": _midnight_timestamp(end + timedelta(days=1)),
            "bucket_width": "1d",
            "limit": page_size,
        }
        if self._settings.openai_project_id:
            params["project_ids"] = [self._settings.openai_project_id]
        headers = {"Authorization": f"Bearer {self._settings.openai_admin_key}"}
        buckets: list[dict[str, Any]] = []
        for _ in range(MAX_PAGES):
            response = await self._http.get(f"{OPENAI_API}{path}", params=params, headers=headers)
            response.raise_for_status()
            body = cast(dict[str, Any], response.json())
            buckets.extend(cast(list[dict[str, Any]], body.get("data") or []))
            next_page = cast(str | None, body.get("next_page"))
            if not body.get("has_more") or not next_page:
                break
            params["page"] = next_page
        return buckets
