"""A worker-local cancellation boundary for a job's final output."""
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable

_before_publish: ContextVar[Callable[[], None] | None] = ContextVar("before_publish", default=None)


@contextmanager
def publication_scope(check: Callable[[], None]):
    token = _before_publish.set(check)
    try:
        yield
    finally:
        _before_publish.reset(token)


def begin_publication():
    # Direct imports and synchronous studio calls have no queued cancellation.
    check = _before_publish.get()
    if check is not None:
        check()
