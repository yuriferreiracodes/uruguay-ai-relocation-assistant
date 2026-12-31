"""Rules for the list of official pages, so a page is never registered but unused."""

from urllib.parse import urlparse

import pytest

from app.knowledge.sources import OFFICIAL_CATEGORIES, SOURCES, OfficialSource, sources_for

# Every page goes into the prompt, so each one costs tokens and time.
MAX_SOURCES_PER_CATEGORY = 4


@pytest.mark.parametrize("source", SOURCES, ids=lambda source: source.title)
def test_every_source_is_used_in_all_its_categories(source: OfficialSource) -> None:
    for category in source.categories:
        assert source in sources_for(category), category


@pytest.mark.parametrize("category", sorted({c for s in SOURCES for c in s.categories}))
def test_no_category_has_too_many_sources(category: str) -> None:
    assert len(sources_for(category)) <= MAX_SOURCES_PER_CATEGORY


@pytest.mark.parametrize("category", sorted(OFFICIAL_CATEGORIES))
def test_official_categories_read_specific_pages(category: str) -> None:
    """Home pages only have news and menus: the answer must come from a page on the subject."""
    for source in sources_for(category):
        assert not is_home_page(source.url), source.url


def is_home_page(url: str) -> bool:
    """A bare domain, gub.uy/<ministry> or gub.uy/<ministry>/direccion-<office>."""
    parts = [part for part in urlparse(url).path.split("/") if part]
    return len(parts) < 2 or (len(parts) == 2 and parts[1].startswith("direccion-"))


def test_the_cedula_page_is_read_for_documents() -> None:
    assert any("Cédula" in source.title for source in sources_for("documents"))
