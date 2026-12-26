"""Slows down whoever guesses passwords (RNF 1.11).

The failures are kept in memory: the app runs in one process, and losing them on a restart only gives a few more tries.
They count by address and user, so nobody can lock another person out from somewhere else, and by address alone, for
whoever tries one password on many users. The front desk shares an address: that is why its limit is higher.
"""
from datetime import datetime, timedelta
from threading import Lock

WINDOW = timedelta(minutes=15)
USER_TRIES, ADDRESS_TRIES = 5, 30


class LoginThrottle:
    def __init__(self) -> None:
        self._failures: dict[tuple[str, str], list[datetime]] = {}
        self._lock = Lock()

    def _recent(self, key: tuple[str, str], now: datetime) -> list[datetime]:
        return [t for t in self._failures.get(key, []) if t > now - WINDOW]

    def minutes_to_wait(self, address: str, username: str, now: datetime) -> int:
        """0 if the person can try."""
        with self._lock:
            for key, tries in (((address, username), USER_TRIES), ((address, ''), ADDRESS_TRIES)):
                recent = self._recent(key, now)
                if len(recent) >= tries:
                    left = recent[-tries] + WINDOW - now
                    return max(1, -(-int(left.total_seconds()) // 60))
        return 0

    def failed(self, address: str, username: str, now: datetime) -> bool:
        """Notes the failure. True if it is the one that reached the limit of the user."""
        with self._lock:
            for key in ((address, username), (address, '')):
                self._failures[key] = [*self._recent(key, now), now]
            for key in [k for k, times in self._failures.items() if times[-1] <= now - WINDOW]:
                del self._failures[key]
            return len(self._failures[address, username]) == USER_TRIES

    def succeeded(self, address: str, username: str) -> None:
        with self._lock:
            self._failures.pop((address, username), None)

    def clear(self) -> None:
        with self._lock:
            self._failures.clear()


logins = LoginThrottle()
