"""Bounded, scoped evidence for WatchBug Smart mode only."""
from __future__ import annotations
import ast
import json

MAX_EVENTS = 12
MAX_TRACE = 6000
MAX_SOURCE_LINES = 120
MAX_SOURCE_CHARS = 24000


def encoded_size(value):
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def basename(value):
    return str(value or "").replace("\\", "/").rsplit("/", 1)[-1]


def head_tail(value, limit):
    s = str(value or "")
    if len(s) <= limit:
        return s, False
    marker = "\n[... evidence omitted; request original if needed ...]\n"
    n = (limit-len(marker))//2
    return s[:n] + marker + s[-n:], True


def compact_incident(legacy):
    """Preserve distinct incident events, counts, primary failure, and origin refs.
    Only exact repeated messages/tracebacks/fault locations are deduplicated.
    """
    groups = {}
    for e in legacy.get("events", []):
        key = json.dumps([e.get("message"), e.get("traceback"), e.get("fault_location")],
                         sort_keys=True, ensure_ascii=False)
        if key not in groups:
            trace, cut = head_tail(e.get("traceback"), MAX_TRACE)
            groups[key] = {**e, "traceback": trace, "occurrences": 0,
                           "log_refs": [], "traceback_truncated": cut}
        g = groups[key]
        g["occurrences"] += 1
        ref = {"log": basename(e.get("log")), "timestamp": e.get("timestamp")}
        if ref not in g["log_refs"] and len(g["log_refs"]) < 8:
            g["log_refs"].append(ref)
    events = list(groups.values())
    # Preserve events with the most detailed traceback ahead of generic stop notices.
    events.sort(key=lambda e: bool(e.get("traceback")), reverse=True)
    out = {k:v for k,v in legacy.items() if k != "events"}
    out.update(events=events[:MAX_EVENTS], unique_events=len(events),
               events_truncated=bool(legacy.get("events_truncated") or len(events)>MAX_EVENTS),
               duplicates_removed=len(legacy.get("events",[]))-len(events))
    return out


def source_window(text, fault, file_id, start=None, end=None):
    """Return complete lines only; no line-number changes in the text."""
    lines=text.splitlines(keepends=True)
    total=len(lines)
    if start is None:
        start=1
        if total>MAX_SOURCE_LINES and basename(file_id)==basename(fault.get("file")):
            at=fault.get("line")
            if type(at) is int and 1<=at<=total:
                start=max(1,at-MAX_SOURCE_LINES//2)
                # Prefer the containing function, if its start is reasonably nearby.
                try:
                    nodes=[n for n in ast.walk(ast.parse(text)) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))
                           and n.lineno<=at<=getattr(n,"end_lineno",n.lineno)]
                    if nodes:
                        n=min(nodes,key=lambda x:x.end_lineno-x.lineno)
                        if at-n.lineno<MAX_SOURCE_LINES-10: start=n.lineno
                except SyntaxError: pass
    if type(start) is not int or start<1 or start>max(1,total):
        raise ValueError("Invalid source start line")
    if end is None: end=start+MAX_SOURCE_LINES-1
    if type(end) is not int or end<start: raise ValueError("Invalid source end line")
    end=min(end,total,start+MAX_SOURCE_LINES-1)
    chosen=[]; size=0
    for line in lines[start-1:end]:
        if size+len(line)>MAX_SOURCE_CHARS: break
        chosen.append(line);size+=len(line)
    if not chosen and lines: raise ValueError("Source line exceeds the safe window size")
    actual_end=start+len(chosen)-1
    return {"file_id":file_id,"source":"".join(chosen),"line_count":total,
            "start_line":start,"end_line":actual_end,"partial":start>1 or actual_end<total,
            "next_start_line":actual_end+1 if actual_end<total else None}


def ordered_files(value, fault):
    files=list(value.get("files", []))
    name=basename(fault.get("file")).lower()
    def rank(fid):
        b=basename(fid).lower()
        return (0 if b==name else 1 if b.startswith("test_") or b.endswith("_test.py") else 2, fid)
    return {**value, "files":sorted(files,key=rank)}


def selected_tools(tools, case):
    """Restrict tool definitions to scoped diagnostics, keep investigation and final submit."""
    import copy
    basic={"get_incident","list_source_files","read_source_file","submit_resolution","read_business_requirements"}
    names=basic|set(case.get("tools",[]))
    filtered=[]
    for tool in tools:
        if tool.get("name") not in names: continue
        t=copy.deepcopy(tool)
        if t["name"]=="read_source_file":
            t["description"]="Read up to 120 complete lines of an allow-listed Python file. Default focuses on the failure when possible. Use start_line/end_line to retrieve more; returned line numbers are original."
            t["input_schema"]["properties"].update(start_line={"type":"integer","minimum":1},end_line={"type":"integer","minimum":1})
        filtered.append(t)
    if not basic-{"read_business_requirements"}<=set(t["name"] for t in filtered):
        raise ValueError("Required WatchBug tools unavailable")
    return filtered


class OptimizedTools:
    def __init__(self, session, tools):
        self.session=session
        self.allowed={t["name"] for t in tools}
        self.visible={}
        self.before_chars=0
        self.after_chars=0
        self.calls=0
        self.duplicates_removed=0

    def call(self,name,args):
        if name not in self.allowed: raise ValueError("Tool not available for this incident")
        if name=="submit_resolution":
            for edit in args.get("changes",[]):
                old=edit["old_text"]; fid=edit["file_id"]
                # Original backend still requires an exact unique full-file match and syntax check.
                # Additional guard: a replacement must be within evidence actually shown to Claude.
                if not old or not any(old in segment for segment in self.visible.get(fid,[])):
                    raise ValueError("Requested edit was not in the visible evidence; read the relevant lines first")
            if args.get("changes") and not any(basename(f).lower().startswith("test_") or basename(f).lower().endswith("_test.py") for f in self.visible):
                raise ValueError("Read relevant tests before proposing a source change")
        value=self.session.call(name,args)
        result=value
        if name=="get_incident":
            candidate=compact_incident(value)
            # Do not inflate already-small evidence just to add optimization metadata.
            if encoded_size(candidate)<encoded_size(value):
                result=candidate
                self.duplicates_removed+=candidate["duplicates_removed"]
        elif name=="list_source_files":
            result=ordered_files(value,self.session.incident.get("fault_location") or {})
        elif name=="read_source_file":
            result=source_window(value["source"], self.session.incident.get("fault_location") or {},
                                 value["file_id"],args.get("start_line"),args.get("end_line"))
            self.visible.setdefault(value["file_id"],[]).append(result["source"])
            # Complete small files already have implicit line numbering from line 1.
            if not result["partial"]:
                result=value
        before=encoded_size(value); after=encoded_size(result)
        self.before_chars+=before;self.after_chars+=after;self.calls+=1
        return result

    def metrics(self):
        return {"original_tool_payload_chars":self.before_chars,
                "sent_tool_payload_chars":self.after_chars,
                "duplicate_log_events_removed":self.duplicates_removed,
                "tool_calls":self.calls}
