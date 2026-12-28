"""WatchBug executive overview — read-only view of existing dashboard data."""
import pandas as pd
import streamlit as st

FIXED = {"FIX_VALIDATED", "LOCATOR_REPAIRED"}
MODE_LABELS = {
    "LIVE_CLAUDE": "Live Claude",
    "REFERENCE": "Offline reference",
    "SMART_CLAUDE": "Smart Claude",
    "LOCAL_DIAGNOSTICS": "Local diagnosis",
    "KNOWLEDGE_REUSE": "Validated knowledge",
    "LOCAL_CHECK": "Local check",
    "": "Not investigated",
}


def render_overview(rows, catalog, status_label, good):
    """Render existing WatchBug queue rows; no scanning, writes, or API calls."""
    demo = [r for r in rows if not str(r["Incident"]).startswith("REAL-")]
    production = [r for r in rows if str(r["Incident"]).startswith("REAL-")]
    fixes = [r for r in demo if r["Status"] in FIXED]
    accepted = [r for r in demo if r["Status"] == "DIAGNOSIS_ACCEPTED"]
    verified = [r for r in demo if r["Status"] == "ALREADY_VALID"]
    pending = [r for r in demo if r["Status"] not in good]
    rca_complete = [r for r in production if r["Status"] == "PRODUCTION_RCA_COMPLETE"]

    st.markdown(
        """<style>
        .wb-overview-accent {height:5px;width:60px;background:#FF7900;
                             border-radius:4px;margin-bottom:12px;}
        </style><div class="wb-overview-accent"></div>""",
        unsafe_allow_html=True,
    )
    st.title("Executive Overview")
    st.subheader("POC validation results")

    a, b, c, d = st.columns(4)
    a.metric("Test scenarios", len(catalog))
    b.metric("Validated fixes", len(fixes))
    c.metric("Accepted diagnoses", len(accepted))
    d.metric("Items needing action", len(pending))
    st.caption("Demo and test results only — validated fixes are not production deployments.")

    left, right = st.columns([3, 2])
    with left:
        st.markdown("**Validation results**")
        outcomes = pd.DataFrame(
            {"Outcome": ["Fix validated", "Diagnosis accepted", "Locator verified", "Needs action"],
             "Items": [len(fixes), len(accepted), len(verified), len(pending)]}
        ).set_index("Outcome")
        st.bar_chart(outcomes, color="#FF7900", horizontal=True)
    with right:
        st.markdown("**Investigation methods**")
        modes = pd.DataFrame([
            {"Method": label, "Items": sum(r.get("Mode", "") == mode for r in demo)}
            for mode, label in MODE_LABELS.items()
        ])
        st.dataframe(modes, hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("Production log investigations")
    a, b, c = st.columns(3)
    a.metric("Logs added", len(production))
    b.metric("RCA reports completed", len(rca_complete))
    c.metric("Awaiting investigation", len(production) - len(rca_complete))
    st.caption("Read-only RCA. Production fixes have not been validated.")

    st.divider()
    st.subheader("Items requiring attention")
    attention = pending + [r for r in production if r["Status"] != "PRODUCTION_RCA_COMPLETE"]
    if attention:
        st.dataframe(
            [{"Project": r["Project"], "Scenario": r["Scenario"],
              "Current status": status_label(r["Status"])}
             for r in attention],
            hide_index=True, use_container_width=True,
        )
    else:
        st.success("No outstanding actions in the current queue.")
