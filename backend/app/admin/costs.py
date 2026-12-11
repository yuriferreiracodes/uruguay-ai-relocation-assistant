"""Reads token usage and spend from the OpenAI organization Usage and Costs APIs.

Those endpoints need an *admin* key (sk-admin-...), which is different from the key the
app uses to call the model. It is only read on the server and never sent to the browser.
"""

import asyncio
from collections import defaultdict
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


def _ts(day: date) -> int:
    return int(datetime.combine(day, time.min, tzinfo=UTC).timestamp())


def _day(ts: int) -> date:
    return datetime.fromtimestamp(ts, tz=UTC).date()


def _results(bucket: dict[str, Any]) -> list[dict[str, Any]]:
    return cast(list[dict[str, Any]], bucket.get("results") or [])


class CostsService:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http = http

    async def report(self, days: int = 30, today: date | None = None) -> CostsReport:
        s = self._settings
        if not s.openai_admin_key:
            return CostsReport(
                configured=False,
                provider="openai",
                model=s.llm_model,
                period_days=days,
                budget_usd=s.monthly_budget_usd,
            )
        try:
            return await self._report(days, today)
        except (KeyError, TypeError, ValueError) as exc:  # unexpected payload
            raise CostsUnavailableError(type(exc).__name__) from exc

    async def _report(self, days: int, today: date | None) -> CostsReport:
        s = self._settings
        budget = s.monthly_budget_usd

        today = today or datetime.now(UTC).date()
        period_start = today - timedelta(days=days - 1)
        month_start = today.replace(day=1)
        # One fetch covers both the chart period and month-to-date spend.
        fetch_start = min(period_start, month_start)
        params: dict[str, Any] = {
            "start_time": _ts(fetch_start),
            "end_time": _ts(today + timedelta(days=1)),
            "bucket_width": "1d",
            "limit": min(PAGE_SIZE, (today - fetch_start).days + 1),
        }
        if s.openai_project_id:
            params["project_ids"] = [s.openai_project_id]

        usage_buckets, cost_buckets = await asyncio.gather(
            self._buckets("/organization/usage/completions", params),
            self._buckets("/organization/costs", params),
        )

        tokens: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for bucket in usage_buckets:
            day = _day(int(bucket["start_time"]))
            for r in _results(bucket):
                for key in ("input_tokens", "output_tokens", "input_cached_tokens"):
                    tokens[day][key] += int(r.get(key) or 0)
                tokens[day]["requests"] += int(r.get("num_model_requests") or 0)

        costs: dict[date, float] = defaultdict(float)
        for bucket in cost_buckets:
            day = _day(int(bucket["start_time"]))
            for r in _results(bucket):
                amount = cast(dict[str, Any], r.get("amount") or {})
                costs[day] += float(amount.get("value") or 0)

        daily = [
            DailyUsage(
                date=d.isoformat(),
                input_tokens=tokens[d]["input_tokens"],
                output_tokens=tokens[d]["output_tokens"],
                requests=tokens[d]["requests"],
                cost_usd=round(costs[d], 6),
            )
            for d in (period_start + timedelta(days=i) for i in range(days))
        ]
        total_in = sum(x.input_tokens for x in daily)
        total_out = sum(x.output_tokens for x in daily)
        total_cost = sum(x.cost_usd for x in daily)
        cached = sum(tokens[d]["input_cached_tokens"] for d in tokens if d >= period_start)
        mtd = round(sum(v for d, v in costs.items() if d >= month_start), 6)

        return CostsReport(
            configured=True,
            provider="openai",
            model=s.llm_model,
            period_days=days,
            budget_usd=budget,
            month_to_date_usd=mtd,
            remaining_usd=round(budget - mtd, 6) if budget is not None else None,
            totals=UsageTotals(
                input_tokens=total_in,
                output_tokens=total_out,
                cached_input_tokens=cached,
                requests=sum(x.requests for x in daily),
                cost_usd=round(total_cost, 6),
                cost_per_1k_tokens_usd=(
                    round(total_cost / (total_in + total_out) * 1000, 6)
                    if total_in + total_out
                    else None
                ),
            ),
            days=daily,
        )

    async def _buckets(self, path: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        try:
            if self._http is not None:
                return await self._fetch(self._http, path, params)
            async with httpx.AsyncClient(timeout=15) as http:
                return await self._fetch(http, path, params)
        except (httpx.HTTPError, ValueError) as exc:
            raise CostsUnavailableError(type(exc).__name__) from exc

    async def _fetch(
        self, http: httpx.AsyncClient, path: str, params: dict[str, Any]
    ) -> list[dict[str, Any]]:
        headers = {"Authorization": f"Bearer {self._settings.openai_admin_key}"}
        buckets: list[dict[str, Any]] = []
        page: str | None = None
        for _ in range(MAX_PAGES):
            query = {**params, **({"page": page} if page else {})}
            resp = await http.get(f"{OPENAI_API}{path}", params=query, headers=headers)
            resp.raise_for_status()
            body = cast(dict[str, Any], resp.json())
            buckets.extend(cast(list[dict[str, Any]], body.get("data") or []))
            page = cast(str | None, body.get("next_page"))
            if not body.get("has_more") or not page:
                break
        return buckets
