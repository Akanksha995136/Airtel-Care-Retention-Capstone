import re
from collections import deque
from common import pd, table
from mock_llm import INJECTION


def guard(text):
    if not text.strip():
        return "empty"
    if len(text) > 300:
        return "too_long"
    if any(k in text.lower() for k in INJECTION):
        return "blocked_keyword"
    if re.search(r"(.)\1{7,}", text, re.S):
        return "repeated_chars"
    return "allow"


class RateLimiter:
    def __init__(self, max_calls=10, window_seconds=60):
        self.times = deque()
        self.limit = max_calls
        self.window = window_seconds

    def allow(self, timestamp):
        while self.times and self.times[0] <= timestamp - self.window:
            self.times.popleft()
        if len(self.times) >= self.limit:
            return False
        self.times.append(timestamp)
        return True


if __name__ == "__main__":
    d = pd.read_csv("data/guard_tests.csv", keep_default_na=False)
    got = d.text.map(guard)
    table(
        "guard_results",
        "test_id expected got pass",
        zip(d.test_id, d.expected, got, got == d.expected),
    )
    limiter = RateLimiter()
    table(
        "rate_limit_results",
        "index timestamp allowed",
        [(i, t, limiter.allow(t)) for i, t in enumerate([*range(12), 59, 60, 61, 70])],
    )
