from typing import get_args

import httpx
import pytest

from app.config import get_settings
from app.knowledge.retriever import (
    MAX_CHARS_PER_SOURCE,
    Retriever,
    _is_allowed,  # pyright: ignore[reportPrivateUsage]
)
from app.knowledge.sources import OFFICIAL_CATEGORIES
from app.schemas.chat import Category


def make(handler: httpx.MockTransport) -> Retriever:
    return Retriever(get_settings(), httpx.AsyncClient(transport=handler, follow_redirects=True))


def no_fetch(req: httpx.Request) -> httpx.Response:
    raise AssertionError("must not fetch")


async def test_official_category_retrieves_content_and_sources() -> None:
    page = "<html><script>x=1</script><body><h1>Residencia</h1><p>Requisitos</p></body></html>"
    r = make(httpx.MockTransport(lambda req: httpx.Response(200, text=page)))
    ctx = await r.retrieve("residency")
    assert ctx.text and "## Residencia\nRequisitos" in ctx.text and "x=1" not in ctx.text
    assert ctx.sources and all(s.retrieved_at for s in ctx.sources)
    assert all(_is_allowed(s.url) for s in ctx.sources)


async def test_each_case_of_a_page_keeps_its_own_requirements() -> None:
    """Without the titles and lists, the LLM asked digital nomads for the common documents."""
    page = """
    <h3>Requisitos</h3><ul>
      <li><p><strong>Permiso com&uacute;n:</strong></p><ul><li>Antecedentes</li></ul></li>
      <li><p><strong>N&oacute;mada digital:</strong></p><ul><li>Declaraci&oacute;n</li></ul></li>
    </ul><h4>Costos</h4><p>55 UI</p>"""
    ctx = await make(httpx.MockTransport(lambda req: httpx.Response(200, text=page))).retrieve(
        "immigration"
    )
    expected = """
## Requisitos
### Permiso común
  - Antecedentes
### Nómada digital
  - Declaración
## Costos
55 UI"""
    assert ctx.text and expected in ctx.text


async def test_the_end_of_a_long_page_is_read() -> None:
    """Residencia legal permanente has 17,800 characters, with the costs after 12,900."""
    page = f"<p>{'x' * 17_800} last requirement</p>"
    ctx = await make(httpx.MockTransport(lambda req: httpx.Response(200, text=page))).retrieve(
        "residency"
    )
    assert ctx.text and "last requirement" in ctx.text


async def test_a_page_over_the_limit_is_cut_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    page = f"<p>{'x' * MAX_CHARS_PER_SOURCE} too far</p>"
    ctx = await make(httpx.MockTransport(lambda req: httpx.Response(200, text=page))).retrieve(
        "residency"
    )
    assert ctx.text and "too far" not in ctx.text
    assert "the end was cut" in caplog.text


async def test_non_official_category_returns_links_without_fetching() -> None:
    ctx = await make(httpx.MockTransport(no_fetch)).retrieve("culture")
    assert ctx.text is None
    assert ctx.sources and all(s.retrieved_at is None for s in ctx.sources)


async def test_every_in_scope_category_has_sources() -> None:
    r = make(httpx.MockTransport(no_fetch))
    skip = {*OFFICIAL_CATEGORIES, "out_of_scope"}
    for category in set(get_args(Category)) - skip:
        assert (await r.retrieve(category)).sources, category


async def test_retrieval_failure_still_returns_links() -> None:
    ctx = await make(httpx.MockTransport(lambda req: httpx.Response(500))).retrieve("citizenship")
    assert ctx.text is None
    assert ctx.sources and all(s.retrieved_at is None for s in ctx.sources)


async def test_cache_avoids_second_fetch() -> None:
    calls = 0

    def handler(req: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, text="<p>hello</p>")

    r = make(httpx.MockTransport(handler))
    await r.retrieve("documents")
    calls_after_first = calls
    await r.retrieve("documents")
    assert calls == calls_after_first


async def test_cached_page_gives_the_same_context() -> None:
    r = make(httpx.MockTransport(lambda req: httpx.Response(200, text="<p>hello</p>")))
    first = await r.retrieve("documents")
    assert first.text
    assert await r.retrieve("documents") == first


async def test_redirect_to_another_domain_is_ignored() -> None:
    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.host == "evil.com":
            return httpx.Response(200, text="<p>evil</p>")
        return httpx.Response(302, headers={"location": "https://evil.com/"})

    ctx = await make(httpx.MockTransport(handler)).retrieve("documents")
    assert ctx.text is None
    assert ctx.sources and all(s.retrieved_at is None for s in ctx.sources)


async def test_page_without_text_is_only_a_link() -> None:
    page = "<html><script>x=1</script></html>"
    ctx = await make(httpx.MockTransport(lambda req: httpx.Response(200, text=page))).retrieve(
        "documents"
    )
    assert ctx.text is None
    assert ctx.sources and all(s.retrieved_at is None for s in ctx.sources)


def test_only_official_domains_allowed() -> None:
    assert _is_allowed("https://www.gub.uy/tramites/x")
    assert _is_allowed("https://www.impo.com.uy")
    assert not _is_allowed("https://evil.com/gub.uy")
    assert not _is_allowed("https://gub.uy.evil.com")
