"""A stack that supports snapshot and rewind operations.

This is a pretty close translation of the `Stack` struct from Rest pest.

https://github.com/pest-parser/pest/blob/3da954b0034643533e597ae0dffa6e31193af475/pest/src/stack.rs#L17

See LICENSE_PEST.txt
"""

from collections.abc import Iterator, Sequence
from typing import overload


class Stack[T](Sequence[T]):
    """A fast array-backed stack supporting nested snapshot and rewind operations."""

    __slots__ = ("_items", "popped", "_snap_len", "_snap_remained", "_snap_popped")

    def __init__(self) -> None:
        self._items: list[T] = []
        self.popped: list[T] = []
        # Parallel arrays avoid tuple allocation/unpacking on every pop()
        self._snap_len: list[int] = []
        self._snap_remained: list[int] = []
        self._snap_popped: list[int] = []

    def empty(self) -> bool:
        """Return True if this stack is empty."""
        return not self._items

    def peek(self) -> T:
        """Return the item at the top of the stack without removing it."""
        return self._items[-1]

    def push(self, item: T) -> None:
        """Push item onto the stack."""
        self._items.append(item)

    def append(self, item: T) -> None:
        """Push item onto the stack."""
        self._items.append(item)

    def pop(self) -> T:
        """Pop and return the top item from the stack."""
        items = self._items
        size = len(items)
        popped = items.pop()
        if self._snap_remained and size == self._snap_remained[-1]:
            self._snap_remained[-1] = size - 1
            self.popped.append(popped)
        return popped

    def clear(self) -> None:
        """Remove all items from the stack, preserving snapshot state for restore()."""
        items = self._items
        if not items:
            return

        if not self._snap_remained:
            items.clear()
            return

        remained = self._snap_remained[-1]
        if remained > 0:
            # Only items up to `remained` belonged to the snapshot;
            # anything above `remained` was pushed after the checkpoint.
            self.popped.extend(items[remained - 1 :: -1])
            self._snap_remained[-1] = 0

        items.clear()

    def checkpoint(self) -> None:
        """Take a snapshot of the current stack."""
        n = len(self._items)
        self._snap_len.append(n)
        self._snap_remained.append(n)
        self._snap_popped.append(len(self.popped))

    def ok(self) -> None:
        """Commit the most recent snapshot, keeping all changes."""
        if not self._snap_len:
            return

        self._snap_len.pop()
        remained = self._snap_remained.pop()
        self._snap_popped.pop()

        # Propagate watermark down if this checkpoint popped below the parent's
        # watermark
        if self._snap_remained and remained < self._snap_remained[-1]:
            self._snap_remained[-1] = remained

    def restore(self) -> None:
        """Rewind the stack to the most recent snapshot, or clear if none exists."""
        if not self._snap_len:
            self._items.clear()
            self.popped.clear()
            return

        target_len = self._snap_len.pop()
        remained = self._snap_remained.pop()
        popped_base = self._snap_popped.pop()

        items = self._items
        if remained < len(items):
            del items[remained:]

        if target_len > remained:
            # Slice with negative step restores in reverse order without an extra copy
            stop = popped_base - 1 if popped_base > 0 else None
            items.extend(self.popped[:stop:-1])
            del self.popped[popped_base:]

    @overload
    def __getitem__(self, index: int) -> T: ...

    @overload
    def __getitem__(self, index: slice) -> list[T]: ...

    def __getitem__(self, index: int | slice) -> T | list[T]:
        return self._items[index]

    def __len__(self) -> int:
        return len(self._items)

    def __iter__(self) -> Iterator[T]:
        return iter(self._items)

    def __bool__(self) -> bool:
        return bool(self._items)

    def __reversed__(self) -> Iterator[T]:
        return reversed(self._items)
