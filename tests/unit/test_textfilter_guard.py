from backend.inference.textfilter import ThinkStripper
from backend.security.guard import check_request

ORIGINS = ["http://127.0.0.1:8765"]
TOKEN = "secret-token"


def _feed_all(parts):
    s = ThinkStripper()
    out = "".join(s.feed(p) for p in parts) + s.flush()
    return out, s


def test_strip_think_block_split_across_chunks():
    out, s = _feed_all(["Hel", "lo <thi", "nk>secret plan</th", "ink> world"])
    assert out == "Hello world"
    assert s.thinking_chars == len("secret plan")


def test_plain_text_passthrough_and_lone_angle_bracket():
    out, _ = _feed_all(["a < b", " and <t", "able>"])
    assert out == "a < b and <table>"


def test_unterminated_think_is_dropped():
    out, _ = _feed_all(["<think>never ends"])
    assert out == ""


def test_guard_blocks_dns_rebinding():
    assert check_request({"host": "evil.com"}, "/api/x", ORIGINS, TOKEN) == "host not allowed"


def test_guard_blocks_foreign_origin():
    h = {"host": "127.0.0.1:8765", "origin": "https://evil.example"}
    assert check_request(h, "/api/x", ORIGINS, TOKEN) == "origin not allowed"


def test_guard_allows_same_origin_browser_and_token_clients():
    assert check_request({"host": "127.0.0.1:8765", "sec-fetch-site": "same-origin"}, "/api/x", ORIGINS, TOKEN) is None
    assert check_request({"host": "localhost:8765", "authorization": "Bearer secret-token"}, "/v1/models", ORIGINS, TOKEN) is None


def test_guard_rejects_cross_site_without_origin_and_bad_token():
    h = {"host": "127.0.0.1:8765", "sec-fetch-site": "cross-site"}
    assert check_request(h, "/api/x", ORIGINS, TOKEN) is not None
    h2 = {"host": "127.0.0.1:8765", "authorization": "Bearer wrong"}
    assert check_request(h2, "/v1/chat/completions", ORIGINS, TOKEN) is not None


def test_guard_health_is_open():
    assert check_request({"host": "127.0.0.1:8765"}, "/health", ORIGINS, TOKEN) is None
