"""Real online lookups (Wikipedia, DuckDuckGo, Google News / BBC RSS). Opt-in, needs the internet:

    pytest -m online tests/integration/test_online.py -v

They check that the real services still answer in the format KOCHERLA expects, in English,
Telugu and Hindi. YouTube is not tested here because it needs the user's own API key.
"""
import pytest

from backend.tools import online

pytestmark = [pytest.mark.online]


@pytest.mark.parametrize("query,lang,expect_source", [
    ("Charminar", "en", "Wikipedia (en)"),
    ("చార్మినార్", "te", "Wikipedia (te)"),
    ("ताजमहल", "hi", "Wikipedia (hi)"),
])
def test_real_web_search(query, lang, expect_source):
    try:
        r = online.web_search(query, lang)
    except online.OnlineError as e:
        if e.code == "websearch_offline":
            pytest.skip("no internet")
        raise
    assert r["results"], r
    assert any(x["source"] == expect_source for x in r["results"]), r["sources"]
    assert all(x["text"] and len(x["text"]) <= online.MAX_TEXT + 1 for x in r["results"])


@pytest.mark.parametrize("topic,lang,script", [
    ("", "en", None), ("", "te", r"[\u0C00-\u0C7F]"), ("", "hi", r"[\u0900-\u097F]"), ("cricket", "en", None),
])
def test_real_news(topic, lang, script):
    import re
    import time

    try:
        r = online.news_headlines(topic, lang)
    except online.OnlineError as e:
        if e.code == "news_offline":
            pytest.skip("no internet")
        raise
    assert r["items"], r
    assert all(x["title"] and x["url"].startswith("https://") for x in r["items"])
    assert all(x["published"] is None or time.time() - x["published"] < online.MAX_AGE_S for x in r["items"])
    if script:  # Telugu / Hindi feeds really are in Telugu / Hindi
        assert sum(bool(re.search(script, x["title"])) for x in r["items"]) >= len(r["items"]) // 2
