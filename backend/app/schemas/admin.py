from datetime import datetime

from pydantic import BaseModel, Field


class DailyUsage(BaseModel):
    date: str  # YYYY-MM-DD (UTC)
    input_tokens: int
    output_tokens: int
    requests: int
    cost_usd: float


class UsageTotals(BaseModel):
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int
    requests: int
    cost_usd: float
    cost_per_1k_tokens_usd: float | None  # blended: cost / (input + output) * 1000


class CostsReport(BaseModel):
    configured: bool  # False when OPENAI_ADMIN_KEY is missing: nothing to show yet
    provider: str
    model: str
    period_days: int
    budget_usd: float | None
    month_to_date_usd: float | None = None
    remaining_usd: float | None = None
    totals: UsageTotals | None = None
    days: list[DailyUsage] = []
    updated_at: datetime | None = None  # when the provider was read
    stale: bool = False  # True when it could not be read now: these are the last known numbers


class LoginRequest(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(max_length=256)


class AdminSession(BaseModel):
    email: str
