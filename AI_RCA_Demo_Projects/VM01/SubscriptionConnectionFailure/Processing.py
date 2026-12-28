def open_portal(tcp_reachable, session_ready):
    """Fixture contract: no submission until a session and portal connectivity are confirmed.
    An unreachable portal requires operations investigation, not a code change.
    """
    if not session_ready:
        raise RuntimeError("Browser session unavailable")
    if not tcp_reachable:
        raise ConnectionError("Simulated DemoPortal portal TCP connectivity probe failed before upload")
    return "PORTAL_READY"
