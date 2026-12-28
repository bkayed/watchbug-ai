"""Concise, local-only optimization metrics for the existing Streamlit dashboard."""
from __future__ import annotations
import streamlit as st

MODES={"SMART":"Smart optimized (local + knowledge → Claude)","LOCAL_ONLY":"Local + knowledge only",
       "SMART_CLAUDE":"Smart Claude","LOCAL_DIAGNOSTICS":"Local diagnosis","KNOWLEDGE_REUSE":"Validated knowledge"}

def _safe_int(v):
    return v if type(v) is int and v>=0 else 0

def render_summary(report):
    opt=(report or {}).get("optimization")
    if not isinstance(opt,dict): return
    route=opt.get("route")
    local=route=="LOCAL_DIAGNOSTICS"
    reused=route=="KNOWLEDGE_REUSE"
    usage=_safe_int(opt.get("input_tokens"))+_safe_int(opt.get("output_tokens"))+_safe_int(opt.get("cache_read_input_tokens"))+_safe_int(opt.get("cache_creation_input_tokens"))
    before=_safe_int(opt.get("original_tool_payload_chars")); after=_safe_int(opt.get("sent_tool_payload_chars"))
    saving=f"{(before-after)/before:+.1%}" if before else "—"
    st.markdown("### Cost intelligence")
    a,b,c,d=st.columns(4)
    a.metric("Investigation route","Local" if local else "Knowledge reuse" if reused else "Smart Claude")
    b.metric("Model requests",_safe_int(opt.get("model_requests")))
    c.metric("Recorded tokens",f"{usage:,}")
    cost=opt.get("cost_usd")
    cost_display=f"${cost:.4f}" if isinstance(cost,(int,float)) and cost>=0 else "—"
    d.metric("Estimated AI cost",cost_display,help="Estimated from configured model rates and recorded usage; not an invoice.")
    if local:
        st.success("Local evidence matched the incident. No Claude request; diagnosis still requires review.")
    elif reused:
        st.success("Exact validated knowledge matched current source and diagnostics. Zero Claude requests. Review and fresh tests required.")
        st.caption("Prior incident: "+str((report.get("knowledge") or {}).get("source_incident","—")))
    else:
        x,y,z=st.columns(3)
        x.metric("Tools available",f"{opt.get('available_tools','—')}/{opt.get('baseline_tools','—')}")
        y.metric("Tool payload change",saving,help="Original vs compacted JSON character count for executed tools. Positive means fewer characters; not a token or cost saving.")
        z.metric("Duplicate events removed",_safe_int(opt.get("duplicate_log_events_removed")))
        with st.expander("Token budgets"):
            st.write(f"Input: {(_safe_int(opt.get('input_tokens'))+_safe_int(opt.get('cache_read_input_tokens'))+_safe_int(opt.get('cache_creation_input_tokens'))):,} / {_safe_int(opt.get('input_budget')):,}")
            st.write(f"Output: {_safe_int(opt.get('output_tokens')):,} / {_safe_int(opt.get('output_budget')):,}")
            st.caption("Input preflight is approximate; token counts come from returned usage. No actual-invoice or baseline savings claim.")
    st.caption("Scope: packaged synthetic incidents only. No automatic repair, production log access, or business process execution added.")

def render_portfolio(reports):
    opts=[r.get("optimization") for r in reports.values() if isinstance(r,dict) and isinstance(r.get("optimization"),dict)]
    if not opts:return
    local=sum(o.get("route") in ("LOCAL_DIAGNOSTICS","KNOWLEDGE_REUSE") for o in opts)
    requests=sum(_safe_int(o.get("model_requests")) for o in opts)
    tokens=sum(sum(_safe_int(o.get(k)) for k in ("input_tokens","output_tokens","cache_read_input_tokens","cache_creation_input_tokens")) for o in opts)
    with st.container(border=True):
        st.markdown("**Smart investigation summary**")
        a,b,c,d=st.columns(4)
        a.metric("Current Smart reports",len(opts))
        b.metric("Zero-API proposals",f"{local}/{len(opts)}")
        c.metric("Model requests",requests)
        d.metric("Recorded tokens",f"{tokens:,}")
        st.caption("Latest linked reports only, not cumulative billing or a measurement of cost savings.")
