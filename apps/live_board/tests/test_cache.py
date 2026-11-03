from apps.live_board.main import Cache

def test_cache_serves_last_good_on_failure():
    cache = Cache(ttl_seconds=60)
    cache.store({"temperature_c": 20.0}, at=0)   # stored at t=0
    # queried far later (t=10000) with a 60s TTL → value is stale but still served
    value, stale = cache.get(now=10_000)
    assert value == {"temperature_c": 20.0}
    assert stale is True

def test_cache_fresh_within_ttl():
    cache = Cache(ttl_seconds=60)
    cache.store({"temperature_c": 20.0}, at=1000)
    value, stale = cache.get(now=1030)
    assert stale is False
