import re

HEAD = re.compile(r"^(\d+)\s+(\d+\.\d+)\s+(.*)$")
NAME = re.compile(r"^(\w+)\(")
RESUMED = re.compile(r"^<\.\.\. (\w+) resumed>(.*)$")
DUR = re.compile(r"\s*<(\d+\.\d+)>\s*$")
RET = re.compile(r"^(0x[0-9a-fA-F]+|-?\d+|\?)(?:\s+([A-Z][A-Z0-9_]+))?")
UNFINISHED = " <unfinished ...>"


def split_result(text):
    # text looks like: args) = ret ERRNO (msg) <dur>
    dur = None
    m = DUR.search(text)
    if m:
        dur = float(m.group(1))
        text = text[:m.start()]
    if " = " not in text:
        return None
    args, result = text.rsplit(" = ", 1)
    m = RET.match(result.strip())
    if not m:
        return None
    raw = m.group(1)
    if raw == "?":
        ret = None
    elif raw.startswith("0x"):
        ret = int(raw, 16)
    else:
        ret = int(raw)
    if args.endswith(")"):
        args = args[:-1]
    return {"args": args, "ret": ret, "errno": m.group(2), "duration": dur}


def make_call(tid, ts, name, args, res):
    return {
        "kind": "call",
        "tid": tid,
        "ts": ts,
        "name": name,
        "args": args,
        "ret": res["ret"],
        "errno": res["errno"],
        "duration": res["duration"],
        "ok": res["errno"] is None,
    }


class StraceParser:
    def __init__(self):
        self.pending = {}  # tid -> (ts, name, args) of unfinished calls

    def feed(self, line):
        m = HEAD.match(line.strip())
        if not m:
            return None
        tid, ts, rest = int(m.group(1)), float(m.group(2)), m.group(3)

        if rest.startswith("---"):
            sig = rest.strip("- ").split(" ")[0]
            return {"kind": "signal", "tid": tid, "ts": ts, "name": sig}
        if rest.startswith("+++"):
            return {"kind": "exit", "tid": tid, "ts": ts, "text": rest.strip("+ ")}

        r = RESUMED.match(rest)
        if r:
            start = self.pending.pop(tid, None)
            res = split_result(r.group(2))
            if res is None:
                return None
            call_ts = start[0] if start else ts
            args = (start[2] if start else "") + res["args"]
            return make_call(tid, call_ts, r.group(1), args.strip(), res)

        nm = NAME.match(rest)
        if not nm:
            return None
        if rest.endswith(UNFINISHED):
            args = rest[nm.end():-len(UNFINISHED)]
            self.pending[tid] = (ts, nm.group(1), args)
            return None
        res = split_result(rest[nm.end():])
        if res is None:
            return None
        return make_call(tid, ts, nm.group(1), res["args"], res)