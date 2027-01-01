"""How much memory this process takes, and giving back what it no longer uses (docs/deploy.md, "Pamięć").

Arranging a schedule needs a few hundred megabytes for half a minute. glibc keeps such memory for later after it is
freed, so without `give_back` the solver's worker stays at its largest size until it is restarted.
"""

import contextlib
import ctypes
import gc
import os
from pathlib import Path

STATM = Path("/proc/self/statm")


def used_mb() -> int | None:
    """Memory the process holds now (resident set). None where the system does not say (macOS)."""
    try:
        pages = int(STATM.read_text().split()[1])
    except OSError:
        return None
    return pages * os.sysconf("SC_PAGE_SIZE") // 2**20


def give_back() -> None:
    """Return freed memory to the system. Does nothing where the C library has no `malloc_trim` (macOS, Alpine)."""
    gc.collect()
    with contextlib.suppress(AttributeError):
        ctypes.CDLL(None).malloc_trim(0)
