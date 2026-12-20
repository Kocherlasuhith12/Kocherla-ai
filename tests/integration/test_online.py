"""Real online lookups (Wikipedia, DuckDuckGo). Opt-in, needs the internet:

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
