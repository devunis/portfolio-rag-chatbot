import asyncio

from app.rate_limit import FixedWindowRateLimiter


class ManualClock:
    """Injectable monotonic clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def test_inactive_keys_are_evicted_after_window() -> None:
    async def scenario() -> None:
        clock = ManualClock()
        limiter = FixedWindowRateLimiter(10, clock=clock)

        for index in range(500):
            assert await limiter.allow(f"client-{index}")
        assert limiter.tracked_keys == 500

        clock.advance(61)
        assert await limiter.allow("new-client")
        assert limiter.tracked_keys == 1

    asyncio.run(scenario())


def test_per_ip_limit_survives_other_clients_activity() -> None:
    async def scenario() -> None:
        clock = ManualClock()
        limiter = FixedWindowRateLimiter(3, clock=clock)

        for _ in range(3):
            assert await limiter.allow("client-a")
        assert not await limiter.allow("client-a")

        for index in range(200):
            assert await limiter.allow(f"noise-{index}")

        assert not await limiter.allow("client-a")
        assert limiter.tracked_keys == 201

    asyncio.run(scenario())


def test_evicted_key_starts_a_fresh_window() -> None:
    async def scenario() -> None:
        clock = ManualClock()
        limiter = FixedWindowRateLimiter(2, clock=clock)

        assert await limiter.allow("client-a")
        assert await limiter.allow("client-a")
        assert not await limiter.allow("client-a")

        clock.advance(61)
        assert await limiter.allow("client-b")
        assert limiter.tracked_keys == 1

        assert await limiter.allow("client-a")
        assert await limiter.allow("client-a")
        assert not await limiter.allow("client-a")

    asyncio.run(scenario())


def test_key_count_is_bounded_under_high_cardinality() -> None:
    async def scenario() -> None:
        clock = ManualClock()
        limiter = FixedWindowRateLimiter(5, max_keys=10, clock=clock)

        for index in range(100):
            assert await limiter.allow(f"client-{index}")
            assert limiter.tracked_keys <= 10

        for _ in range(4):
            assert await limiter.allow("client-99")
        assert not await limiter.allow("client-99")

    asyncio.run(scenario())


def test_live_keys_are_not_evicted_before_their_window_ends() -> None:
    async def scenario() -> None:
        clock = ManualClock()
        limiter = FixedWindowRateLimiter(2, cleanup_interval_seconds=5, clock=clock)

        assert await limiter.allow("client-a")
        clock.advance(30)
        assert await limiter.allow("client-b")
        assert limiter.tracked_keys == 2

        assert await limiter.allow("client-a")
        assert not await limiter.allow("client-a")

    asyncio.run(scenario())


def test_window_expiry_still_resets_an_active_key() -> None:
    async def scenario() -> None:
        clock = ManualClock()
        limiter = FixedWindowRateLimiter(2, clock=clock)

        assert await limiter.allow("client-a")
        assert await limiter.allow("client-a")
        assert not await limiter.allow("client-a")

        clock.advance(61)
        assert await limiter.allow("client-a")

    asyncio.run(scenario())
