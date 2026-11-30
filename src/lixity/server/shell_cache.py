"""Byte-bounded retention of published workspace HTML."""

from collections import OrderedDict
from threading import Lock

from .dashboard_shell import DashboardShell


class WorkspaceShellCache:
    """Keep live workspace shells by exact view prefix in access order."""

    def __init__(self, budget: int) -> None:
        self._budget = budget
        self._lock = Lock()
        self._views: set[str] = set()
        self._shells: OrderedDict[str, DashboardShell] = OrderedDict()
        self._size = 0

    def register(self, view: str) -> None:
        with self._lock:
            self._views.add(view)

    def close(self, view: str) -> None:
        with self._lock:
            self._views.discard(view)
            self._remove(view)

    def _remove(self, view: str) -> None:
        shell = self._shells.pop(view, None)
        if shell is not None:
            self._size -= len(shell.body)

    def get(self, view: str) -> DashboardShell | None:
        with self._lock:
            shell = self._shells.get(view)
            if shell is not None:
                self._shells.move_to_end(view)
            return shell

    def put(self, view: str, shell: DashboardShell) -> None:
        size = len(shell.body)
        with self._lock:
            if view not in self._views:
                return
            self._remove(view)
            if size > self._budget:
                return
            while self._size + size > self._budget:
                self._remove(next(iter(self._shells)))
            self._shells[view] = shell
            self._size += size
