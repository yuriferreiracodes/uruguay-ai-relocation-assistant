import asyncio
import html
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from urllib.parse import urlparse

import httpx

from app.config import Settings
from app.http import new_http_client
from app.knowledge.sources import ALLOWED_DOMAINS, OFFICIAL_CATEGORIES, sources_for
from app.schemas.chat import Source

logger = logging.getLogger(__name__)

# Every page in sources.py fits today. This only guards the prompt against a page that grows.
MAX_CHARS_PER_SOURCE = 20000

# An expired page is still used while a new copy is downloaded, up to this age.
MAX_PAGE_AGE_SECONDS = 7 * 24 * 60 * 60
WARM_UP_DOWNLOADS = 4  # at the same time, to be gentle with the official sites


@dataclass
class RetrievedContext:
    text: str | None = None
    sources: list[Source] = field(default_factory=list[Source])


@dataclass(frozen=True)
class _Page:
    text: str
    retrieved_at: str  # YYYY-MM-DD (UTC)
    cached_at: float  # time.monotonic() value, only used to expire the cache


def _is_allowed(url: str) -> bool:
    host = urlparse(url).hostname or ""
    return any(host == domain or host.endswith(f".{domain}") for domain in ALLOWED_DOMAINS)


def _html_to_text(raw: str) -> str:
    """The text of the page, keeping its headings and lists as Markdown.

    One page often covers several cases (a common and a digital nomad permit). Without its
    structure, the LLM mixes the requirements of one case with another.
    """
    raw = re.sub(r"(?is)<(script|style|noscript|svg|nav|header|footer)\b.*?</\1>", " ", raw)
    depth = 0  # of nested lists

    def mark(match: re.Match[str]) -> str:
        nonlocal depth
        closing, tag = match[1], match[2].lower()
        if tag in ("ul", "ol"):
            depth = max(0, depth - 1) if closing else depth + 1
            return "\n"
        if tag == "li" and not closing:
            return "\n" + "  " * (depth - 1) + "- "
        if re.fullmatch("h[1-6]", tag):
            return "\n" if closing else "\n## "
        if tag in ("strong", "b"):
            return "**"
        return "\n" if tag == "br" or (closing and tag in ("p", "div", "tr", "li")) else " "

    raw = re.sub(r"(?s)<!--.*?-->|<![^>]*>|\s+", " ", raw)
    text = html.unescape(re.sub(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)[^>]*>", mark, raw))
    text = text.replace("****", "")  # empty bold tags
    lines = [re.sub(r"(?<=\S)\s+", " ", line).rstrip() for line in text.split("\n")]
    # gub.uy writes the title of each case as a bold list item: make it a real heading.
    lines = [re.sub(r"^\s*(?:- )?\*\*([^*]+?):? ?\*\*$", r"### \1", line) for line in lines]
    return "\n".join(
        line if line.lstrip().startswith("- ") else line.lstrip()  # only lists are indented
        for line in lines
        if line.strip(" -*#")
    )


class Retriever:
    """Fetches curated official pages. Only URLs from sources.py are ever requested."""

    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._http = http or new_http_client(timeout=settings.retrieval_timeout_seconds)
        self._cache: dict[str, _Page] = {}
        self._downloads: dict[str, asyncio.Task[_Page | None]] = {}  # in progress, by URL

    async def aclose(self) -> None:
        for download in self._downloads.values():
            download.cancel()
        await self._http.aclose()

    async def warm_up(self) -> None:
        """Download every official page, so the first question about a subject does not wait."""
        slots = asyncio.Semaphore(WARM_UP_DOWNLOADS)

        async def load(url: str) -> None:
            async with slots:
                await self._get_page(url)

        urls = {s.url for category in OFFICIAL_CATEGORIES for s in sources_for(category)}
        await asyncio.gather(*(load(url) for url in urls))
        logger.info("official pages ready: %d of %d", len(self._cache), len(urls))

    async def retrieve(self, category: str) -> RetrievedContext:
        selected = sources_for(category)
        if not selected:
            return RetrievedContext()
        if category not in OFFICIAL_CATEGORIES:
            # Reference links only: these answers are not grounded in fetched pages, so
            # there is nothing to retrieve and no retrieval date to report.
            return RetrievedContext(sources=[Source(title=s.title, url=s.url) for s in selected])

        pages = await asyncio.gather(
            *(self._get_page(source.url) for source in selected), return_exceptions=True
        )
        sources: list[Source] = []
        texts: list[str] = []
        for source, page in zip(selected, pages, strict=True):
            if isinstance(page, BaseException) or page is None:
                sources.append(Source(title=source.title, url=source.url))
                continue
            sources.append(
                Source(title=source.title, url=source.url, retrieved_at=page.retrieved_at)
            )
            texts.append(
                f"[{source.title} — {source.url} — retrieved {page.retrieved_at}]\n{page.text}"
            )
        return RetrievedContext(text="\n\n".join(texts) or None, sources=sources)

    async def _get_page(self, url: str) -> _Page | None:
        """The cached or downloaded page, or None when there is no official text to use."""
        if not _is_allowed(url):
            return None
        page = self._cache.get(url)
        age = time.monotonic() - page.cached_at if page else 0
        if page and age < self._settings.retrieval_cache_ttl_seconds:
            return page
        download = self._start_download(url)
        if page and age < MAX_PAGE_AGE_SECONDS:
            return page  # retrieved_at tells its real date; the next question gets the new copy
        # shield: another question may be waiting for the same download.
        return await asyncio.shield(download)

    def _start_download(self, url: str) -> asyncio.Task[_Page | None]:
        """Download the page into the cache, or join the download already in progress."""
        if url not in self._downloads:
            self._downloads[url] = asyncio.create_task(self._download(url))
            self._downloads[url].add_done_callback(lambda _: self._downloads.pop(url))
        return self._downloads[url]

    async def _download(self, url: str) -> _Page | None:
        text = await self._download_text(url)
        if not text:
            return None
        today = datetime.now(UTC).strftime("%Y-%m-%d")
        page = _Page(text, retrieved_at=today, cached_at=time.monotonic())
        self._cache[url] = page
        return page

    async def _download_text(self, url: str) -> str | None:
        try:
            response = await self._http.get(url)
            response.raise_for_status()
        except httpx.HTTPError:
            logger.warning("retrieval failed for %s", url)
            return None
        if not _is_allowed(str(response.url)):  # redirected to another site
            return None
        text = _html_to_text(response.text)
        if len(text) > MAX_CHARS_PER_SOURCE:
            logger.warning("%s has %d characters: the end was cut", url, len(text))
        return text[:MAX_CHARS_PER_SOURCE]
