class SessionNotCreatedException(Exception):
    """Local simulation of a Selenium session creation exception."""


def start_browser(browser_major, driver_major):
    """Fixture contract: major versions must match. Report mismatch; do not bypass it."""
    if browser_major != driver_major:
        raise SessionNotCreatedException(
            f"Edge driver supports major {driver_major}; installed Edge major is {browser_major}")
    return "SESSION_READY"
