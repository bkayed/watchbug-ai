"""Read-only WatchBug Knowledge Center."""
from __future__ import annotations
import os
import streamlit as st
import KnowledgeBase as kb
from DiagnosticTools import CAT

def render_page():
    st.title("Resolution Knowledge Center")
    st.caption("Local memory from reviewed synthetic resolutions. No model retraining or automatic deployment.")
    try: counts=kb.metrics()
    except Exception as exc:
        st.error("Knowledge storage unavailable: "+type(exc).__name__);return
    a,b,c,d=st.columns(4)
    a.metric("Learned resolutions",counts["active"])
    b.metric("Accepted diagnoses",counts["diagnoses"])
    c.metric("Zero-API reused proposals",counts["reused"])
    d.metric("Reused fixes revalidated",counts["revalidated"])
    if not counts["active"]:
        st.info("Review a new synthetic RCA and submit a successful validation to learn its resolution. Automated smoke tests are not treated as developer approval.")
        return
    st.markdown("### Search validated knowledge")
    a,b=st.columns([1,2])
    pid=a.selectbox("Project",list(CAT),format_func=lambda p:p+" · "+CAT[p]["name"],key="kb_project")
    query=b.text_input("Search error or resolution",placeholder="e.g. missing amount",key="kb_query")
    use_semantic=st.checkbox("Use configured local embedding model",value=False,disabled=not bool(os.getenv("WATCHBUG_EMBEDDING_MODEL")))
    if st.button("Search knowledge",type="primary",key="kb_search") or not query:
        try: entries,method=kb.search(pid,query,semantic=use_semantic)
        except Exception as exc: st.error("Knowledge search failed: "+type(exc).__name__);return
        st.caption(method+" · similarity is advisory, never automatic repair authorization.")
        if not entries:st.info("No reviewed knowledge for this project.")
        for item in entries:
            with st.container(border=True):
                l,r=st.columns([3,1]);l.write(item["root_cause"]);r.caption(item["status"])
                st.text(item["recommendation"])
                st.caption(f"Source {item['source_incident']} · {item['source_mode']} · {item['learned_at'][:10]}"+
                           (f" · Similarity {item['score']:.3f}" if item["score"] is not None else ""))
    st.caption("Only exact same-project fingerprint, source/tests, business rules and current diagnostics can reconstruct a patch candidate. Every reuse requires fresh review and regression validation.")
