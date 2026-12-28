"""Linux process sampling for one private ACE worker and its descendants."""
from time import monotonic

import psutil


def critical_memory():
    # The decoder can allocate many GiB after a long period of stable usage.
    # Use MemAvailable (including reclaimable page cache), not MemFree.
    return psutil.virtual_memory().available < 1024**3 and psutil.swap_memory().free < 512 * 1024**2


class Usage:
    def __init__(self, pid):
        self.pid = pid
        self.previous = {}
        self.last = monotonic()

    def sample(self):
        now = monotonic()
        elapsed = now - self.last
        current = {}
        rss = delta = 0
        try:
            parent = psutil.Process(self.pid)
            for process in [parent, *parent.children(recursive=True)]:
                with process.oneshot():
                    times = process.cpu_times()
                    seconds = times.user + times.system
                    rss += process.memory_info().rss
                    current[process.pid] = seconds
                    # All processes are spawned after this monitor starts.
                    delta += max(0, seconds - self.previous.get(process.pid, 0))
        except psutil.Error:
            return {}
        self.previous, self.last = current, now
        memory = psutil.virtual_memory()
        return dict(cpu=round(100 * delta / max(.01, elapsed)),
                    rss_mb=rss // 2**20, available_mb=memory.available // 2**20)
