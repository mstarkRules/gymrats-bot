from src.core.rate_limit import WINDOW_SECONDS, RateLimiter


def test_limits_each_user_and_resets_after_the_window():
    now = 0.0
    limiter = RateLimiter(2, clock=lambda: now)
    assert [limiter.excess("ana") for _ in range(4)] == [0, 0, 1, 2]
    assert limiter.excess("bia") == 0
    now = WINDOW_SECONDS
    assert limiter.excess("ana") == 0
