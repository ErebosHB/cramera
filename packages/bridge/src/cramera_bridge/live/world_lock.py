"""
The lock the live publisher holds while it reads or writes the world it publishes.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from typing_extensions import TYPE_CHECKING, Callable, Dict, List, Optional, Self

if TYPE_CHECKING:
    from semantic_digital_twin.world import World

# %% lock


@dataclass
class PublisherLock:
    """
    A reentrant lock held while the publisher reads or writes the world, which holds the
    attached world's own lock as well, taken first.

    The world calls the publisher back while it holds its own lock, as when its model
    changes, so a thread holding only the publisher's lock and then waiting for the
    world's would wait for that callback forever, and it for the thread.
    """

    attached_world: Callable[[], Optional[World]]
    """
    The world the publisher has attached, if any.
    """

    publisher_lock: threading.RLock = field(default_factory=threading.RLock, init=False)
    """
    The publisher's own lock, taken after the world's.
    """

    world_locks_held: Dict[int, List[Optional[threading.RLock]]] = field(
        default_factory=dict, init=False
    )
    """
    The world's lock each acquisition not released yet took, by thread and innermost
    last; None where no world was attached.
    """

    def acquire(self, blocking: bool = True, timeout: float = -1) -> bool:
        """
        Take the attached world's lock, then the publisher's.

        :param blocking: Whether to wait for the locks.
        :param timeout: How long to wait for both at most, in seconds; -1 waits as long
            as it takes.
        :return: Whether both were taken; neither is held otherwise.
        """
        deadline = None if timeout < 0 else time.monotonic() + timeout
        while True:
            world = self.attached_world()
            world_lock = None if world is None else world.state.world_lock
            if world_lock is not None and not world_lock.acquire(
                blocking, self.remaining_time(deadline)
            ):
                return False
            if not self.publisher_lock.acquire(blocking, self.remaining_time(deadline)):
                if world_lock is not None:
                    world_lock.release()
                return False
            if self.attached_world() is world:
                self.world_locks_held.setdefault(threading.get_ident(), []).append(
                    world_lock
                )
                return True
            # Another world was attached while this thread waited: take its lock.
            self.publisher_lock.release()
            if world_lock is not None:
                world_lock.release()

    def release(self) -> None:
        """
        Release the publisher's lock, then the world's lock the matching :meth:`acquire`
        took.
        """
        thread = threading.get_ident()
        held = self.world_locks_held[thread]
        world_lock = held.pop()
        if not held:
            del self.world_locks_held[thread]
        self.publisher_lock.release()
        if world_lock is not None:
            world_lock.release()

    @staticmethod
    def remaining_time(deadline: Optional[float]) -> float:
        """
        :param deadline: When waiting has to end, on the monotonic clock; None for never.
        :return: How long a lock may still be waited for, in seconds; -1 for as long as
            it takes.
        """
        return -1 if deadline is None else max(0.0, deadline - time.monotonic())

    def __enter__(self) -> Self:
        self.acquire()
        return self

    def __exit__(self, *exception: object) -> None:
        self.release()
