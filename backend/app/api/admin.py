import logging
import secrets
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Request

from app.admin.costs import CostsService, CostsUnavailableError
from app.api.rate_limit import enforce_rate_limit
from app.config import get_settings
from app.schemas.admin import CostsReport

logger = logging.getLogger(__name__)

router = APIRouter()

PERIODS = (7, 30, 90)  # days the panel can show


async def require_admin(request: Request) -> None:
    """Bearer ADMIN_TOKEN. Without ADMIN_TOKEN the admin API does not exist (404).

    Local development (APP_ENV=development, no ADMIN_TOKEN) skips the token so the panel
    opens straight away. The production image sets APP_ENV=production.
    """
    settings = get_settings()
    token = settings.admin_token
    if not token and settings.app_env == "development":
        return
    if not token:
        raise HTTPException(404, "Not found.")
    given = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if not secrets.compare_digest(given.encode(), token.encode()):
        raise HTTPException(401, "Invalid admin token.")


@lru_cache
def get_costs_service() -> CostsService:
    return CostsService(get_settings())


@router.get(
    "/admin/costs",
    response_model=CostsReport,
    # Rate limit first, so the token cannot be brute-forced.
    dependencies=[Depends(enforce_rate_limit), Depends(require_admin)],
)
async def costs(days: int = 30, service: CostsService = Depends(get_costs_service)) -> CostsReport:
    if days not in PERIODS:
        raise HTTPException(422, "Invalid request.")
    try:
        return await service.report(days)
    except (CostsUnavailableError, KeyError, TypeError, ValueError) as exc:
        logger.warning("costs report failed: %s", type(exc).__name__)
        raise HTTPException(502, "Could not read usage from the provider.") from exc
