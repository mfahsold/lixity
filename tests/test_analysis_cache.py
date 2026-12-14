"""Identity and bounds of the reusable paragraph-profile cache."""

from lixity.server.analysis_cache import ParagraphAnalysisCache


def test_key_is_stable_and_separates_every_input():
    base = ParagraphAnalysisCache.key("a" * 64, "en", {"language": "en", "x": [1, 2]})
    assert base == ParagraphAnalysisCache.key("a" * 64, "en", {"x": [1, 2], "language": "en"})
    assert base != ParagraphAnalysisCache.key("b" * 64, "en", {"language": "en", "x": [1, 2]})
    assert base != ParagraphAnalysisCache.key("a" * 64, "de", {"language": "en", "x": [1, 2]})
    assert base != ParagraphAnalysisCache.key("a" * 64, "en", {"language": "en", "x": [1, 3]})


def test_cache_keeps_a_bounded_number_of_entries():
    cache = ParagraphAnalysisCache(max_entries=2, max_paragraphs=10)
    cache.put("a", [1])
    cache.put("b", [2])
    assert cache.get("a") == [1]
    cache.put("c", [3])
    assert cache.get("a") == [1]
    assert cache.get("b") is None
    assert cache.get("c") == [3]


def test_cache_rejects_profiles_beyond_the_paragraph_budget():
    cache = ParagraphAnalysisCache(max_entries=1, max_paragraphs=3)
    cache.put("small", [1, 2])
    cache.put("huge", [1, 2, 3, 4])
    assert cache.get("huge") is None
    assert cache.get("small") == [1, 2]


def test_cache_clear_drops_retained_profiles():
    cache = ParagraphAnalysisCache()
    cache.put("a", [1])
    cache.clear()
    assert cache.get("a") is None
