"""Bounded process-local PDF cache with per-key single-flight builds."""
from collections import OrderedDict
from threading import Condition
from time import monotonic


class PDFCache:
    def __init__(self, max_bytes=8 * 1024 * 1024, max_entries=32, ttl=60):
        self.max_bytes, self.max_entries, self.ttl = max_bytes, max_entries, ttl
        self.entries = OrderedDict()
        self.size = 0
        self.inflight = set()
        self.condition = Condition()

    def _purge_expired_locked(self, now):
        for old_key, (deadline, data) in list(self.entries.items()):
            if deadline <= now:
                del self.entries[old_key]
                self.size -= len(data)

    def clear(self):
        with self.condition:
            self.entries.clear()
            self.size = 0
            self.condition.notify_all()

    def get_or_build(self, key, build):
        # The condition lock is never held while rendering. Different reports can
        # build concurrently; only duplicate builds of the same key wait.
        with self.condition:
            self._purge_expired_locked(monotonic())
            while True:
                if key in self.entries:
                    self.entries.move_to_end(key)
                    return self.entries[key][1]
                if key not in self.inflight:
                    self.inflight.add(key)
                    break
                self.condition.wait()
        try:
            data = build()
        except BaseException:
            with self.condition:
                self.inflight.remove(key)
                self.condition.notify_all()
            raise
        with self.condition:
            if self.max_entries > 0 and len(data) <= self.max_bytes:
                while self.entries and (self.size + len(data) > self.max_bytes
                                        or len(self.entries) >= self.max_entries):
                    _, (_, old_data) = self.entries.popitem(last=False)
                    self.size -= len(old_data)
                self.entries[key] = (monotonic() + self.ttl, data)
                self.size += len(data)
            self.inflight.remove(key)
            self.condition.notify_all()
        return data


pdf_cache = PDFCache()
