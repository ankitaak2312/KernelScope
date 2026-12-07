from app.collectors.concurrency import ConcurrencyCollector
from app.collectors.memory import MemoryCollector
from app.collectors.process import ProcessCollector
from app.collectors.syscall_recorder import SyscallCollector


def build_collectors(full, syscalls=False, lock_log=None):
    # None means the default process and memory sampling used by the memory tab
    if not full:
        return None
    collectors = [ProcessCollector(), MemoryCollector(), ConcurrencyCollector(lock_log)]
    if syscalls:
        collectors.append(SyscallCollector())
    return collectors