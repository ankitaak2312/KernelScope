from app.services.sampler import DEFAULT_INTERVAL, Sampler

active = {}


def start(pid, interval=DEFAULT_INTERVAL, collectors=None):
    s = Sampler(pid, interval, collectors)
    inv_id = s.start()
    active[inv_id] = s
    return inv_id


def stop(inv_id):
    s = active.pop(inv_id, None)
    if s is None:
        return None
    s.stop()
    return s.error or ""


def stop_all():
    for inv_id in list(active):
        stop(inv_id)