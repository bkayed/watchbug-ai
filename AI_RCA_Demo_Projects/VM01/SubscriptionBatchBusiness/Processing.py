"""Simulated DemoPortal response handling; no external calls."""


def plan_reactivation(uploaded_customers, total, success, failed):
    if len(uploaded_customers) != len(set(uploaded_customers)):
        raise ValueError("Duplicate customer codes in upload file")
    if min(total, success, failed) < 0:
        raise ValueError("Negative DemoPortal count")
    if total != len(uploaded_customers) or total != success + failed:
        raise ValueError("DemoPortal summary does not match uploaded file")
    if success == 0:
        return "ZERO_REACTIVATION"
    return "READY_FOR_REACTIVATION"
