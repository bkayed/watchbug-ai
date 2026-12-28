"""Metadata-only WatchBug tracing. No raw prompts, logs, source, credentials, or tool results."""
from __future__ import annotations

# WATCHBUG_COST_OPTIMIZATION_V1
# Smart route metadata only
import contextvars
import functools
import hashlib
import json
import os
import re
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / "Output" / "AgentActivity"
ACTIVE = contextvars.ContextVar("wb_activity", default=None)
OBSERVER = contextvars.ContextVar("wb_activity_observer", default=None)

VALID_STATUS = {
    "FIX_PROPOSED", "RCA_COMPLETE", "FIX_VALIDATED", "DIAGNOSIS_ACCEPTED",
    "DIAGNOSIS_NEEDS_EVIDENCE", "VALIDATION_FAILED", "REJECTED",
    "PRODUCTION_RCA_COMPLETE", "LOCATOR_REPAIRED", "ALREADY_VALID",
    "REPAIR_FAILED", "REPAIR_PROPOSED", "ROLLED_BACK", "REVIEW_REQUIRED",
    "METADATA_APPROVAL_REQUIRED", "SOURCE_CHANGED_REVIEW_REQUIRED",
    "PENDING_RCA",
}
# Published rates for this model (USD per million tokens), not a billing quote.
# Cache writes (5 min/1 h) cannot be priced reliably without the applicable cache TTL.
RATES = {"claude-sonnet-5-5": (2.0, 10.0)}
NAME = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")


def _name(v, fallback="Unknown"):
    return v if isinstance(v, str) and NAME.fullmatch(v) else fallback


def _status(v):
    return v if isinstance(v,str) and v in VALID_STATUS else "UNKNOWN"


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def _count(v):
    return v if type(v) is int and v >= 0 else None


def report_signature(value):
    """Hash a report in memory to link a run to the exact current report."""
    if not isinstance(value, dict):
        return None
    try:
        return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=False).encode()).hexdigest()
    except (TypeError, ValueError):
        return None


def _usage(response):
    usage = getattr(response, "usage", None)
    if usage is None:
        return None
    v = {}
    for field in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
        n = _count(getattr(usage, field, None))
        if n is not None:
            v[field] = n
    return v if "input_tokens" in v and "output_tokens" in v else None


def token_summary(trace):
    calls = [e for e in trace["events"] if e.get("kind") == "model" and e.get("state") == "completed"]
    recorded = [e for e in calls if e.get("usage")]
    fields = ("input_tokens","output_tokens","cache_creation_input_tokens","cache_read_input_tokens")
    vals = {k: sum(e["usage"].get(k, 0) for e in recorded) for k in fields}
    complete = bool(calls) and len(recorded) == len(calls) and not any(
        e.get("kind") == "model" and e.get("state") in ("running","failed") for e in trace["events"]
    )
    if not recorded:
        return {**vals, "available": False, "complete": False, "cost_usd": None}
    cost = None
    # Avoid inventing cost for cached tokens or unknown models.
    if complete and not vals["cache_creation_input_tokens"] and not vals["cache_read_input_tokens"]:
        rates = [RATES.get(e.get("model")) for e in recorded]
        if all(rates):
            cost = sum((e["usage"]["input_tokens"] * r[0] + e["usage"]["output_tokens"] * r[1])/1_000_000 for e,r in zip(recorded,rates))
    return {**vals, "available": True, "complete": complete, "cost_usd": cost}


def _write(data):
    """Atomic unique temporary file. One worker owns a trace; viewers only read."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / (data["run_id"]+".json")
    temp = OUT / (data["run_id"]+"."+uuid.uuid4().hex+".tmp")
    try:
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink(missing_ok=True)


class Run:
    def __init__(self, incident_id, project_id, mode, kind):
        self.start = time.monotonic()
        self.data = {
            "schema":1, "run_id":uuid.uuid4().hex, "incident_id":_name(incident_id),
            "project_id":_name(project_id), "mode":_name(mode), "kind":_name(kind),
            "started_at":_now(), "updated_at":_now(), "state":"running",
            "duration_seconds":0.0, "result_status":"UNKNOWN", "report_signature":None,
            "events":[], "storage_error":False
        }
        self.publish()

    def publish(self):
        self.data["updated_at"] = _now()
        self.data["duration_seconds"] = round(time.monotonic()-self.start,3)
        if len(self.data["events"]) <= 1000:
            try:
                self.data["storage_error"] = False
                _write(self.data)
            except OSError:
                self.data["storage_error"] = True
        observer = OBSERVER.get()
        if observer:
            try:
                observer(self.data)
            except Exception:
                # Presentation errors may not interrupt the existing investigation.
                pass

    @contextmanager
    def span(self, kind, label, **meta):
        event = {"id":uuid.uuid4().hex,"kind":kind,"label":_name(label),
                 "started_at":_now(),"offset_seconds":round(time.monotonic()-self.start,3),
                 "state":"running","duration_seconds":None}
        event.update(meta)
        self.data["events"].append(event)
        start = time.monotonic()
        self.publish()
        try:
            yield event
        except BaseException as exc:
            event["state"] = "failed"
            event["error_type"] = _name(type(exc).__name__)
            raise
        else:
            event["state"] = "completed"
        finally:
            event["duration_seconds"] = round(time.monotonic()-start,3)
            self.publish()

    def finish(self, result=None, error=None, sig=None):
        self.data["state"] = "failed" if error else "completed"
        if error is not None:
            self.data["error_type"] = _name(type(error).__name__)
        if isinstance(result, dict):
            self.data["result_status"] = _status(result.get("status"))
        self.data["report_signature"] = sig
        if isinstance(result, dict) and result.get('mode') in ('LOCAL_DIAGNOSTICS','SMART_CLAUDE','KNOWLEDGE_REUSE'):
            self.data['mode'] = result['mode']
        self.publish()


@contextmanager
def observe(callback):
    token = OBSERVER.set(callback)
    try:
        yield
    finally:
        OBSERVER.reset(token)


def _run(fn, incident, mode, kind, call, sig=None):
    if ACTIVE.get():
        return call()
    run = Run(incident.get("incident_id"), incident.get("project_id"), mode, kind)
    token = ACTIVE.set(run)
    try:
        # Captures the actual function runtime, including local work and any report writes.
        with run.span("stage", {"investigation":"investigation","review":"review_validation","production":"read_only_rca","locator":"live_locator"}.get(kind,"operation")):
            result = call()
        run.finish(result, sig=sig or (report_signature(result) if kind!="review" else None))
        return result
    except BaseException as exc:
        run.finish(error=exc, sig=sig)
        raise
    finally:
        ACTIVE.reset(token)


def trace_investigation(fn):
    @functools.wraps(fn)
    def wrapped(i, mode, *args, **kwargs):
        return _run(fn, i, mode, "investigation", lambda:fn(i,mode,*args,**kwargs))
    return wrapped


def trace_review(fn):
    @functools.wraps(fn)
    def wrapped(i, *args, **kwargs):
        # Read the same report for linkage only; do not bypass hash review.
        current = None
        try:
            current = fn.__globals__["get_report"](i)
        except Exception:
            pass
        mode = current.get("mode", "UNKNOWN") if isinstance(current,dict) else "UNKNOWN"
        return _run(fn,i,mode,"review",lambda:fn(i,*args,**kwargs),report_signature(current))
    return wrapped


def run_real(fn, incident, *args, **kwargs):
    # Caller provides only the incident ID to the persisted trace. The raw evidence is not recorded.
    return _run(fn,{"incident_id":incident.get("incident_id") or "Unknown","project_id":"PRODUCTION"},
                "LIVE_CLAUDE","production",lambda:fn(*args,**kwargs))


def run_locator(fn, *args, **kwargs):
    """Time the actual locator action; expose returned tool list without inventing tool timings."""
    mode = "LIVE_CLAUDE" if kwargs.get("apply") else "LOCAL_CHECK"
    def call():
        run=ACTIVE.get()
        with run.span("operation","locator_run"):
            result=fn(*args,**kwargs)
        if isinstance(result,dict):
            for item in result.get("tool_calls",[]):
                if isinstance(item,dict):
                    run.data["events"].append({"id":uuid.uuid4().hex,"kind":"tool",
                        "label":_name(item.get("tool")),"state":"recorded",
                        "duration_seconds":None,"offset_seconds":None})
            run.publish()
        return result
    if ACTIVE.get():
        return fn(*args,**kwargs)
    return _run(fn,{"incident_id":"D017-LIVE","project_id":"D017"},mode,"locator",call)


def trace_tool(fn):
    @functools.wraps(fn)
    def wrapped(self, name, args, *a, **kw):
        run = ACTIVE.get()
        if run is None:
            return fn(self,name,args,*a,**kw)
        with run.span("tool", _name(name)) as e:
            value = fn(self,name,args,*a,**kw)
            # Do not log arbitrary result content. A completed tool call is not proof of success.
            if isinstance(value,dict) and value.get("accepted") is False:
                e["result"] = "rejected_result"
            elif isinstance(value,dict) and value.get("is_error") is True:
                e["result"] = "error_result"
            else:
                e["result"] = "returned"
            return value
    return wrapped


def trace_model_call(create, *args, **kwargs):
    run = ACTIVE.get()
    if run is None:
        return create(*args,**kwargs)
    model = _name(kwargs.get("model"))
    with run.span("model", "claude_request", model=model) as e:
        response = create(*args,**kwargs)
        e["usage"] = _usage(response)
        return response


def load_runs(limit=300):
    """Read only owned JSON traces, most recently updated first."""
    if not OUT.is_dir():
        return []
    paths=[]
    for p in OUT.glob("*.json"):
        try:
            if re.fullmatch(r"[0-9a-f]{32}\.json",p.name) and not p.is_symlink():
                paths.append((p.stat().st_mtime,p))
        except OSError:
            continue
    runs=[]
    for _,p in sorted(paths,reverse=True)[:limit]:
        try:
            if p.stat().st_size > 2_000_000:
                continue
            data=json.loads(p.read_text(encoding="utf8"))
            if data.get("schema")==1 and data.get("run_id")==p.stem and isinstance(data.get("events"),list):
                runs.append(data)
        except (OSError,ValueError,AttributeError):
            continue
    return runs
