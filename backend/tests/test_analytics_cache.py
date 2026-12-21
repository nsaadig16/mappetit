"""Redis cache of /analytics/similarity (N2 improvement): hits, invalidation by generation and Redis down."""
import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.analytics import cache
from app.config import settings

PARAMS = {"areas": None, "region": None, "min_recipes": 3, "top": 10}
VALUE = {"data": {"areas": []}, "filters": {"min_recipes": 3}, "missing": []}


class FakeRedis:
    """In-memory Redis with only the commands that `cache.py` uses."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.calls = 0

    async def get(self, key: str) -> str | None:
        self.calls += 1
        return self.store.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.calls += 1
        self.store[key] = value

    async def incr(self, key: str) -> int:
        self.calls += 1
        self.store[key] = str(int(self.store.get(key, "0")) + 1)
        return int(self.store[key])


class BrokenRedis(FakeRedis):
    """Redis that does not respond: every command fails."""

    async def get(self, key: str) -> str | None:
        self.calls += 1
        raise RedisConnectionError("connection refused")

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.calls += 1
        raise RedisConnectionError("connection refused")

    async def incr(self, key: str) -> int:
        self.calls += 1
        raise RedisConnectionError("connection refused")


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeRedis:
    """Enables the cache (the other tests have it disabled) with an in-memory Redis."""
    redis = FakeRedis()
    monkeypatch.setattr(settings, "analytics_cache_ttl_seconds", 60)
    monkeypatch.setattr(cache, "_redis", redis)
    monkeypatch.setattr(cache, "_down_until", 0.0)
    return redis


async def test_hit_after_set_and_miss_for_other_params(fake: FakeRedis) -> None:
    gen, cached = await cache.get_similarity(PARAMS)
    assert cached is None
    await cache.set_similarity(gen, PARAMS, VALUE)

    assert (await cache.get_similarity(PARAMS))[1] == VALUE
    assert (await cache.get_similarity({**PARAMS, "top": 5}))[1] is None


async def test_invalidate_hides_previous_results(fake: FakeRedis) -> None:
    gen, _ = await cache.get_similarity(PARAMS)
    await cache.set_similarity(gen, PARAMS, VALUE)
    await cache.invalidate()

    assert (await cache.get_similarity(PARAMS))[1] is None


async def test_result_computed_before_invalidation_is_never_served(fake: FakeRedis) -> None:
    gen, _ = await cache.get_similarity(PARAMS)  # The computation starts...
    await cache.invalidate()  # ...and meanwhile an ETL finishes
    await cache.set_similarity(gen, PARAMS, VALUE)

    assert (await cache.get_similarity(PARAMS))[1] is None


async def test_redis_down_falls_back_and_cools_down(monkeypatch: pytest.MonkeyPatch) -> None:
    broken = BrokenRedis()
    monkeypatch.setattr(settings, "analytics_cache_ttl_seconds", 60)
    monkeypatch.setattr(cache, "_redis", broken)
    monkeypatch.setattr(cache, "_down_until", 0.0)

    assert await cache.get_similarity(PARAMS) == (None, None)
    calls = broken.calls
    # During the pause it is not retried (neither read nor stored) and no error is raised
    assert await cache.get_similarity(PARAMS) == (None, None)
    await cache.set_similarity("0", PARAMS, VALUE)
    assert broken.calls == calls
    # The invalidation is still attempted
    await cache.invalidate()
    assert broken.calls == calls + 1


async def test_disabled_cache_does_not_touch_redis(fake: FakeRedis, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "analytics_cache_ttl_seconds", 0)

    assert await cache.get_similarity(PARAMS) == (None, None)
    await cache.invalidate()
    assert fake.calls == 0
