"""WatchBug Agent Activity UI. Original Streamlit observability design."""
from __future__ import annotations

# WATCHBUG_COST_OPTIMIZATION_V1
import CostUI as _wb_cost_ui
from datetime import datetime, timezone
from html import escape
import streamlit as st
import AgentTrace as tr

OR = "#FF7900"
LABELS = {
    "get_incident": ("Load incident", "Evidence"),
    "list_source_files": ("Discover source files", "Evidence"),
    "read_source_file": ("Inspect source", "Evidence"),
    "check_driver_version": ("Compare browser and driver", "Diagnostic"),
    "check_driver_path": ("Verify driver path", "Diagnostic"),
    "check_connectivity": ("Check connectivity", "Diagnostic"),
    "check_input_files": ("Check required files", "Diagnostic"),
    "validate_excel_schema": ("Validate Excel structure", "Diagnostic"),
    "check_file_freshness": ("Check report freshness", "Diagnostic"),
    "read_business_requirements": ("Read business rules", "Evidence"),
    "get_previous_resolution": ("Find previous resolutions", "Evidence"),
    "propose_edge_driver_repair": ("Propose driver recovery", "Proposal"),
    "submit_resolution": ("Submit RCA and recommendation", "Proposal"),
    "inspect_locator_dom": ("Inspect locator evidence", "Diagnostic"),
    "inspect_locator_failure": ("Check failing selector", "Diagnostic"),
    "relocate_element": ("Find candidate element", "Diagnostic"),
    "validate_locator": ("Validate candidate selector", "Validation"),
    "submit_locator_resolution": ("Submit locator repair", "Proposal"),
    "claude_request": ("Claude model request", "Model"),
    "locator_run": ("Live Selenium locator action", "Browser check"),
}
MODES = {"LIVE_CLAUDE":"Live Claude", "REFERENCE":"Offline reference", "LOCAL_CHECK":"Local check"}
MODES.update(_wb_cost_ui.MODES)
STATUS = {
    "FIX_PROPOSED":("Review required","amber"),
    "RCA_COMPLETE":("Review diagnosis","amber"),
    "FIX_VALIDATED":("Demo fix validated","green"),
    "DIAGNOSIS_ACCEPTED":("Diagnosis accepted","green"),
    "DIAGNOSIS_NEEDS_EVIDENCE":("Evidence required","amber"),
    "VALIDATION_FAILED":("Validation failed","red"),
    "REJECTED":("Rejected","red"),
    "PRODUCTION_RCA_COMPLETE":("Read-only RCA complete","blue"),
    "LOCATOR_REPAIRED":("Locator repaired (test scope)","green"),
    "ALREADY_VALID":("Locator verified","green"),
    "REPAIR_PROPOSED":("Review repair","amber"),
    "REPAIR_FAILED":("Repair failed","red"),
    "PENDING_RCA":("Awaiting investigation","muted"),
    "REVIEW_REQUIRED":("Review required","amber"),
    "METADATA_APPROVAL_REQUIRED":("Awaiting approval","amber"),
    "SOURCE_CHANGED_REVIEW_REQUIRED":("Source changed; review again","amber"),
    "ROLLED_BACK":("Repair rolled back","amber"),
    "UNKNOWN":("No validated outcome","muted"),
}
CSS = """
<style>
.wba{font-family:Inter,Segoe UI,Arial,sans-serif;background:#12151a;color:#eef2f6;
 border:1px solid #272d36;border-radius:18px;padding:24px 25px 22px;line-height:1.45;
 box-shadow:0 14px 36px rgba(20,26,40,.10);overflow:hidden}
.wba *{box-sizing:border-box}
.wba-head{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:21px;flex-wrap:wrap}
.wba-brand{display:flex;align-items:center;gap:12px}
.wba-mark{background:#ff7900;border-radius:11px;padding:0;width:42px;height:42px;display:grid;place-items:center;font-family:monospace;
 font-size:23px;font-weight:800;color:#12151a}
.wba-title{font-size:21px;font-weight:800;letter-spacing:-.045em;margin:0}
.wba-sub{font-size:12px;color:#a0adbc;margin:2px 0 0}
.wba-pill{display:inline-flex;align-items:center;gap:7px;font-size:11.5px;font-weight:700;
 border-radius:6px;padding:6px 10px;border:1px solid #46505f;color:#c1cbd8;white-space:nowrap}
.wba-pill:before{content:"";display:block;width:7px;height:7px;border-radius:50%;background:currentColor}
.wba-pill.green{color:#73e3ab;background:#11372c;border-color:#245b45}
.wba-pill.orange,.wba-pill.amber{color:#ffd29c;background:#3b2a1a;border-color:#6e4928}
.wba-pill.red{color:#ffaaa5;background:#452427;border-color:#703c40}
.wba-pill.blue{color:#a5cfff;background:#1d3149;border-color:#3d5270}
.wba-pill.muted{color:#b9c2cd;background:#272d36;border-color:#46505f}
.wba-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-bottom:22px}
.wba-metric{background:#1c2129;border:1px solid #2f3744;border-radius:11px;padding:14px 15px;min-width:0}
.wba-metric small{display:block;color:#aeb8c4;font-size:11.5px;font-weight:600}
.wba-metric strong{display:block;color:#f7f8fa;font-size:25px;font-weight:800;letter-spacing:-.04em;overflow-wrap:anywhere;margin-top:5px}
.wba-metric em{display:block;font-style:normal;color:#95a3b3;font-size:11px;margin-top:4px}
.wba-progress{display:flex;align-items:center;gap:0;border:1px solid #323946;background:#171c23;border-radius:10px;padding:13px 16px;margin:0 0 24px}
.wba-step{display:flex;align-items:center;gap:8px;flex:1;min-width:0;font-size:12px;font-weight:600;color:#aeb8c4}
.wba-step b{display:grid;place-items:center;width:24px;height:24px;border:1px solid #515e70;border-radius:50%;font-size:12px;flex-shrink:0;color:#b3becd}
.wba-step.done b{background:#163b30;color:#83e1b3;border-color:#367c5d}
.wba-step.active b{background:#ff7900;color:#17212b;border-color:#ff7900}
.wba-step.failed b{background:#54292a;color:#ffb4a9;border-color:#84504f}
.wba-connector{height:1px;flex:0 0 18px;background:#414b57;margin:0 6px}
.wba-columns{display:grid;grid-template-columns:minmax(0,1.9fr) minmax(235px,1fr);gap:22px}
.wba-section{font-size:13.5px;font-weight:800;color:#e6edf5;margin:0 0 12px;letter-spacing:.005em}
.wba-timeline{border-left:1px solid #394453;padding-left:15px;margin-left:8px}
.wba-event{position:relative;display:grid;grid-template-columns:minmax(0,1fr) max-content;gap:7px 10px;
 padding:0 0 15px 2px;margin-bottom:2px}
.wba-event:before{content:"";width:10px;height:10px;position:absolute;left:-21px;top:5px;border:2px solid #75808e;
 border-radius:50%;background:#171c23}
.wba-event.completed:before{border-color:#67dca1;background:#67dca1}
.wba-event.running:before{border-color:#ff9d4b;background:#ff9d4b;box-shadow:0 0 0 5px #ff790024;animation:wba-pulse 1.5s infinite}
.wba-event.failed:before{border-color:#ff8785;background:#ff8785}
@keyframes wba-pulse{50%{box-shadow:0 0 0 8px #ff790005}}
.wba-event-title{font-size:13px;font-weight:700;color:#edf1f5;overflow-wrap:anywhere}
.wba-event-meta{font-size:11px;color:#9caaba;margin-top:3px;overflow-wrap:anywhere}
.wba-event-duration{font:12px Consolas,monospace;color:#a8b7c8;text-align:right;white-space:nowrap}
.wba-right{background:#171c23;border:1px solid #303846;border-radius:12px;padding:16px;}
.wba-right .wba-pill{white-space:normal}
.wba-gate{border-top:1px solid #363e49;padding-top:14px;margin-top:16px}
.wba-info{font-size:12px;color:#aeb9c7;margin:8px 0;overflow-wrap:anywhere}
.wba-row{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 0;border-bottom:1px solid #303844;font-size:12px;color:#b1bbc9}
.wba-row span:last-child{font-family:Consolas,monospace;color:#f0f3f8;text-align:right}
.wba-bar{height:9px;background:#313946;border-radius:5px;display:flex;overflow:hidden;margin:12px 0 8px}
.wba-bar i{height:100%;display:block}
.wba-foot{color:#9ca9b8;font-size:11px;line-height:1.55;border-top:1px solid #2e3741;padding-top:12px;margin-top:20px}
.wba-empty{padding:22px;border:1px dashed #414b57;border-radius:9px;color:#a7b4c4;font-size:13px}
@media(max-width:850px){.wba{padding:16px}.wba-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
 .wba-columns{grid-template-columns:1fr}.wba-progress{flex-wrap:wrap;gap:8px}.wba-step{flex:0 0 45%}.wba-connector{display:none}}
</style>
"""


def _e(v):
    return escape(str(v), quote=True)


def _n(value):
    return f"{value:,}" if type(value) is int else "—"


def _dt(v):
    try:
        return datetime.fromisoformat(v).astimezone().strftime("%d %b %H:%M:%S")
    except (ValueError,TypeError,AttributeError):
        return "—"


def _elapsed(v):
    return f"{v:.2f}s" if isinstance(v,(int,float)) and v>=0 else "—"


def _pill(label, color="muted"):
    return f'<span class="wba-pill {_e(color)}">{_e(label)}</span>'


def _age(timestamp):
    try:
        return max(0,(datetime.now(timezone.utc)-datetime.fromisoformat(timestamp)).total_seconds())
    except (ValueError,TypeError):
        return 0


def _state(trace):
    if trace.get("state")=="running":
        # A blocked model request may exceed this timeout; call it "no recent updates", not failed.
        return ("No recent updates","amber") if _age(trace.get("updated_at"))>120 else ("Running","orange")
    return {"completed":("Completed","green"),"failed":("Failed","red"),"recorded":("Archived report","muted")}.get(trace.get("state"),("Unknown","muted"))


def _step(label, state, symbol):
    return f'<div class="wba-step {_e(state)}"><b>{_e(symbol)}</b><span>{_e(label)}</span></div>'


def _timeline(trace):
    events=[e for e in trace.get("events",[]) if e.get("kind")!="stage"]
    if not events:
        return '<div class="wba-empty">No recorded tool or model steps yet.</div>'
    result=[]
    # A span may contain nested work. The enclosing workflow stage is not double-counted.
    for event in events[-70:]:
        name=event.get("label","Unknown")
        label,kind=LABELS.get(name,(str(name).replace("_"," ").title(),"Tool" if event.get("kind")=="tool" else "Event"))
        state=event.get("state","recorded")
        status={"completed":"Returned","failed":"Error","running":"In progress","recorded":"Recorded"}.get(state,"Recorded")
        if event.get("result") in ("rejected_result","error_result"):
            status="Tool reported rejection/error"
            state="failed"
        usage=event.get("usage") or {}
        token_suffix=""
        if usage:
            token_suffix=f' · {_n(usage.get("input_tokens"))} in / {_n(usage.get("output_tokens"))} out'
        error=" · "+str(event["error_type"]) if event.get("error_type") else ""
        dur=_elapsed(event.get("duration_seconds"))
        if state=="running": dur="Running"
        t=_elapsed(event.get("offset_seconds"))
        result.append(f'<div class="wba-event {_e(state)}"><div><div class="wba-event-title">{_e(label)}</div>'
                      f'<div class="wba-event-meta">{_e(kind)} · {_e(status)}{_e(token_suffix)}{_e(error)}</div></div>'
                      f'<div class="wba-event-duration">{_e(dur)}<div class="wba-event-meta">{_e(t if t!="—" else "")}</div></div></div>')
    return '<div class="wba-timeline">'+"".join(result)+'</div>'


def _metric(label,value,footer=""):
    return f'<div class="wba-metric"><small>{_e(label)}</small><strong>{_e(value)}</strong><em>{_e(footer)}</em></div>'


def _tokens(trace):
    if trace.get('mode') in ('LOCAL_DIAGNOSTICS','KNOWLEDGE_REUSE') and trace.get('state') == 'completed':
        return {'available':True,'complete':True,'input_tokens':0,'output_tokens':0,'cache_creation_input_tokens':0,'cache_read_input_tokens':0,'cost_usd':0.0}
    if trace.get("state")=="recorded":
        t=trace.get("recorded_tokens")
        if isinstance(t,dict) and type(t.get("input")) is int and type(t.get("output")) is int:
            return {"available":True,"complete":False,"input_tokens":t["input"],"output_tokens":t["output"],
                    "cache_creation_input_tokens":0,"cache_read_input_tokens":0,"cost_usd":None}
    return tr.token_summary(trace)


def console_html(trace, row=None, gate=None, related=None):
    """Render escaped metadata only. No arbitrary tool response or model content in the UI."""
    related=related or []
    row=row or {}
    mode=MODES.get(trace.get("mode"),trace.get("mode","Unknown"))
    state,state_color=_state(trace)
    events=trace.get("events",[])
    tools=[e for e in events if e.get("kind")=="tool"]
    models=[e for e in events if e.get("kind")=="model"]
    errors=sum(e.get("state")=="failed" or e.get("result") in ("rejected_result","error_result") for e in tools+models)
    tokens=_tokens(trace)
    total=sum(tokens.get(k,0) for k in ("input_tokens","output_tokens","cache_creation_input_tokens","cache_read_input_tokens"))
    cost=tokens.get("cost_usd")
    cost_str=f"${cost:.4f}" if cost is not None else ("Not applicable" if trace.get("mode") in ("REFERENCE","LOCAL_CHECK") else "—")
    if trace.get("kind")=="production" and gate is None:
        gate=trace.get("result_status")
    result=gate or trace.get("result_status","UNKNOWN")
    gate_label,gate_color=STATUS.get(result,("No linked validation","muted"))
    if trace.get("state")=="failed":
        gate_label,gate_color="Run failed","red"
    if trace.get("state")=="running":
        gate_label,gate_color="Awaiting run result","amber"
    is_record=trace.get("state")=="recorded"
    stage=trace.get("kind")
    submitted=result not in ("UNKNOWN","PENDING_RCA") and trace.get("state") in ("completed","recorded")
    complete_gate=result in ("FIX_VALIDATED","DIAGNOSIS_ACCEPTED","LOCATOR_REPAIRED","ALREADY_VALID")
    evidence=bool(tools or models) or is_record
    active=trace.get("state")=="running"
    steps=[
        _step("Request started","done","✓"),
        _step("Evidence & tools","done" if evidence and not active else "active" if active else "","✓" if evidence and not active else "2"),
        _step("RCA result","done" if submitted else "failed" if trace.get("state")=="failed" else "active" if active else "","✓" if submitted else "3"),
        _step("Review / validation","done" if complete_gate else "","✓" if complete_gate else "4"),
    ]
    if stage=="production":
        steps=[_step("Approval / request","done","✓"),_step("Log-only analysis","active" if active else "done" if submitted else "failed" if trace.get("state")=="failed" else "","2" if active else "✓"),_step("RCA result","done" if submitted else "","✓" if submitted else "3"),_step("No repair in scope","","—")]
    if stage=="locator":
        steps=[_step("Locator action","active" if active else "done" if submitted else "failed","1" if active else "✓"),_step("Recorded checks","done" if submitted else "","✓" if submitted else "2"),_step("Locator result","done" if complete_gate else "","✓" if complete_gate else "3")]
    if stage=="review":
        steps=[_step("Review requested","done","✓"),_step("Existing validation","active" if active else "done" if submitted else "failed" if trace.get("state")=="failed" else "","2" if active else "✓"),_step("Review result","done" if submitted else "","✓" if submitted else "3")]
    if is_record: steps=[]  # Do not invent stage timing for historical reports.
    progress=f'<div class="wba-progress">{"<i class=\"wba-connector\"></i>".join(steps)}</div>' if steps else ""
    project=row.get("Project") or trace.get("project_id","Unknown")
    name=row.get("Scenario") or {"review":"Developer review / validation","production":"Production log analysis"}.get(stage,"Agent investigation")
    metrics="".join([
        _metric("Elapsed",_elapsed(trace.get("duration_seconds")),"Recorded duration" if is_record else "Wall-clock time"),
        _metric("Tool calls",_n(len(tools)),f"{errors} reported errors" if not is_record else "Recorded tool list"),
        _metric("Recorded tokens",_n(total) if tokens["available"] else "—","Partial / legacy" if tokens["available"] and not tokens["complete"] else "All returned usage" if tokens["available"] else "No usage reported"),
        _metric("Estimated API cost",cost_str,"Standard uncached rates" if cost is not None else "Not actual invoice"),
    ])
    rt=sum(e.get("duration_seconds") or 0 for e in models)
    tt=sum(e.get("duration_seconds") or 0 for e in tools)
    elapsed=trace.get("duration_seconds")
    bars=""
    if isinstance(elapsed,(float,int)) and elapsed>0 and not is_record:
        # Actual synchronous tool/model spans, excluding outer workflow span.
        mp=max(0,min(100,rt/elapsed*100)); tp=max(0,min(100-mp,tt/elapsed*100))
        other=max(0,100-mp-tp)
        bars=f'<div class="wba-bar"><i style="width:{mp:.2f}%;background:#ff7900"></i><i style="width:{tp:.2f}%;background:#6db9e5"></i><i style="width:{other:.2f}%;background:#46515e"></i></div><div class="wba-info">Orange: model · Blue: tools · Gray: other / current work</div>'
    rows_html="".join(f'<div class="wba-row"><span>{_e(k)}</span><span>{_e(v)}</span></div>' for k,v in (
        ("Model requests",len(models) if not is_record else "—"),
        ("Model duration",_elapsed(rt) if not is_record else "—"),
        ("Tool duration",_elapsed(tt) if not is_record else "—"),
        ("Input tokens",_n(tokens.get("input_tokens")) if tokens["available"] else "—"),
        ("Output tokens",_n(tokens.get("output_tokens")) if tokens["available"] else "—"),
        ("Cache tokens",_n(tokens["cache_creation_input_tokens"]+tokens["cache_read_input_tokens"]) if tokens["available"] and not is_record else "—"),
    ))
    gate_hint="Exact current report linked to validation." if gate else "Run outcome only; current validation is not linked."
    if result=="PRODUCTION_RCA_COMPLETE": gate_hint="Read-only investigation; no repair or tests."
    elif result=="FIX_PROPOSED": gate_hint="Candidate awaits developer approval and isolated tests."
    elif result=="RCA_COMPLETE": gate_hint="Diagnosis awaits review; no repair verified."
    elif result=="FIX_VALIDATED": gate_hint="Isolated demo validation passed. No production deployment."
    elif result=="DIAGNOSIS_ACCEPTED": gate_hint="Diagnosis accepted; no repair verified."
    elif result in ("LOCATOR_REPAIRED","ALREADY_VALID"): gate_hint="Live selector validation in the dedicated test scope."
    if trace.get("kind")=="review" and result=="UNKNOWN": gate_hint="Review outcome is unavailable."
    if gate and row.get("Before") is not None and row.get("After") is not None:
        gate_hint+=f' Tests passed: {row["Before"]} before, {row["After"]} after.'
    review_info=""
    if related:
        review_info='<div class="wba-info">Linked review runs: '+_e(len(related))+'</div>'
    foot=("Historical report: individual step timing and model requests were not captured." if is_record else
          "Live metadata trace. Tool return ≠ successful business recovery. Elapsed and tokens reflect this run only.")
    if stage=="locator": foot+=" Individual locator checks are recorded from the returned audit; step timing and tokens are unavailable."
    if tokens.get("available") and not tokens.get("complete"): foot+=" Token usage may be partial."
    if trace.get("storage_error"): foot+=" Warning: trace could not be saved locally."
    if trace.get("error_type"): foot+=" Run error: "+str(trace["error_type"])+"."
    return (CSS+'<section class="wba"><header class="wba-head"><div class="wba-brand"><div class="wba-mark">W</div>'
            f'<div><div class="wba-title">{_e(project)} / {_e(name)}</div><div class="wba-sub">{_e(mode)} · {_e(_dt(trace.get("started_at")))}</div></div></div>{_pill(state,state_color)}</header>'
            f'<div class="wba-grid">{metrics}</div>{progress}<div class="wba-columns"><div><div class="wba-section">Execution timeline</div>'
            f'{_timeline(trace)}</div><aside class="wba-right"><div class="wba-section">Run telemetry</div>{bars}{rows_html}'
            f'<div class="wba-gate"><div class="wba-section">Validation gate</div>{_pill(gate_label,gate_color)}<div class="wba-info">{_e(gate_hint)}</div>{review_info}</div></aside></div>'
            f'<footer class="wba-foot">{_e(foot)}</footer></section>')


def _live(fn, *args, **kwargs):
    container=st.empty()
    def updated(data):
        container.markdown(console_html(data),unsafe_allow_html=True)
    with tr.observe(updated):
        return fn(*args,**kwargs)


def run_investigation(fn, *args, **kwargs):
    # Dashboard's old progress callback made a duplicated plain-text tool list.
    # AgentTrace now supplies actual start/end events; leave the backend call unchanged.
    kwargs.pop("progress",None)
    return _live(fn,*args,**kwargs)


def run_review(fn,*args,**kwargs):
    return _live(fn,*args,**kwargs)


def run_production(fn, item, *args, **kwargs):
    return _live(tr.run_real,fn,item,*args,**kwargs)

def run_locator(fn,*args,**kwargs):
    return _live(tr.run_locator,fn,*args,**kwargs)


def _legacy(row, report):
    tools=[]
    for e in report.get("tool_calls",[]):
        if not isinstance(e,dict): continue
        tools.append({"kind":"tool","label":tr._name(e.get("tool")),"state":"recorded",
                      "duration_seconds":None,"offset_seconds":None})
    status=tr._status(report.get("status"))
    return {"schema":1,"run_id":"archive-"+str(row["Incident"]),"incident_id":str(row["Incident"]),
            "project_id":str(row["Project"]),"state":"recorded","result_status":status,
            "mode":report.get("mode") or row.get("Mode") or "UNKNOWN","kind":"production" if str(row["Incident"]).startswith("REAL-") else "investigation",
            "started_at":report.get("generated_at") or report.get("started_at"),
            "updated_at":report.get("generated_at") or report.get("finished_at"),
            "duration_seconds":report.get("duration_seconds") or row.get("Seconds"),
            "report_signature":tr.report_signature(report),"events":tools,
            "recorded_tokens":report.get("tokens")}


def _current_reports(rows, incidents, workflow, locator_report, real_incidents):
    reports={}
    by_id={i["incident_id"]:i for i in incidents if isinstance(i,dict) and "incident_id" in i}
    for row in rows:
        iid=str(row["Incident"])
        try:
            if iid=="D017-LIVE":
                report=locator_report
            elif iid in real_incidents:
                report=real_incidents[iid].get("report")
            elif iid in by_id:
                report=workflow.get_report(by_id[iid])
            else: report=None
        except Exception:
            report=None
        if isinstance(report,dict) and report: reports[iid]=report
    return reports


def _select_run(rows, incidents, workflow, locator_report, real_incidents):
    runs=tr.load_runs()
    reports=_current_reports(rows,incidents,workflow,locator_report,real_incidents)
    _wb_cost_ui.render_portfolio(reports)
    row_map={str(r["Incident"]):dict(r) for r in rows}
    # Refresh existing report-linked status from the backend, not a stale snapshot.
    for i in incidents:
        iid=str(i.get("incident_id",""))
        if iid not in reports or iid not in row_map: continue
        report=reports[iid]
        try: validation=workflow.get_validation(i) or {}
        except Exception: validation={}
        row_map[iid]["Status"]=validation.get("status",report.get("status","PENDING_RCA"))
        row_map[iid]["Before"]=(validation.get("before") or {}).get("passed")
        row_map[iid]["After"]=(validation.get("after") or {}).get("passed")
    sigs={iid:tr.report_signature(r) for iid,r in reports.items()}
    owned={(r.get("incident_id"),r.get("report_signature")) for r in runs if r.get("kind")!="review"}
    legacy=[_legacy(row_map[iid],report) for iid,report in reports.items() if (iid,sigs[iid]) not in owned]
    runs.extend(legacy)
    if not runs:
        st.info("Run an investigation from Incident Management to capture live agent steps.")
        return
    st.caption("Agent telemetry is stored locally. Previous reports are labeled as archived; missing step timings are never fabricated.")
    a,b=st.columns([3,2])
    p=a.selectbox("Run type",["All sessions","Investigation","Review / validation","Production RCA","Live locator","Archived reports"],key="wba_filter")
    filt={"Investigation":lambda r:r.get("kind")=="investigation" and r.get("state")!="recorded",
          "Review / validation":lambda r:r.get("kind")=="review",
          "Production RCA":lambda r:r.get("kind")=="production",
          "Live locator":lambda r:r.get("kind")=="locator",
          "Archived reports":lambda r:r.get("state")=="recorded"}
    visible=[r for r in runs if p not in filt or filt[p](r)]
    if not visible:
        st.info("No sessions match this filter.")
        return
    def label(r):
        row=row_map.get(r.get("incident_id"),{})
        kind="Archived" if r.get("state")=="recorded" else r.get("kind","Run").title()
        return f"{row.get('Project',r.get('project_id','Unknown'))} · {kind} · {_state(r)[0]} · {_dt(r.get('started_at'))}"
    lookup={r["run_id"]:r for r in visible}
    names=list(lookup)
    selected=b.selectbox("Session", names, format_func=lambda v:label(lookup[v]),key="wba_select")
    run=lookup[selected]
    iid=run.get("incident_id")
    row=row_map.get(iid,{})
    exact=bool(run.get("report_signature") and run.get("report_signature")==sigs.get(iid))
    gate=row.get("Status") if exact else None
    related=[r for r in runs if r.get("kind")=="review" and r.get("incident_id")==iid and r.get("report_signature")==run.get("report_signature") and r.get("report_signature")]
    st.markdown(console_html(run,row,gate,related),unsafe_allow_html=True)
    if exact and run.get('kind') != 'review': _wb_cost_ui.render_summary(reports.get(iid))
    with st.expander("Session details"):
        st.write("Incident ID:",iid or "—")
        st.write("Session ID:",run["run_id"])
        st.write("Linked to current report:", "Yes" if exact else "No")
        if related: st.dataframe([{"Review time":_dt(r.get("started_at")),"Status":r.get("result_status"),"Duration":_elapsed(r.get("duration_seconds"))} for r in related],hide_index=True,use_container_width=True)


def render_page(rows, incidents, workflow, locator_report=None, real_incidents=None):
    st.title("Agent Activity")
    st.caption("Follow investigation steps, model usage and validation evidence in one place.")
    # Auto-refresh only the read-only activity view, never the developer review or evidence forms.
    # Fragment support is optional so older installations still work via manual refresh.
    def content():
        if st.button("Refresh sessions",key="wba_refresh"): st.rerun()
        _select_run(rows,incidents,workflow,locator_report or {},real_incidents or {})
    # Existing dashboard rows are refreshed on normal Streamlit rerun; fragment polls the trace files.
    # Use normal-page refresh for newly saved report/validation status if needed.
    fragment=getattr(st,"fragment",None)
    if fragment:
        fragment(run_every=3)(content)()
    else:
        content()
