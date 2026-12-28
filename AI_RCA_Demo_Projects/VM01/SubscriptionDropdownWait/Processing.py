def select_reason(states):
    # Synthetic page visibility samples; no Selenium calls.
    for visible in states[:1]:
        if visible: return 'REASON_SELECTED'
    raise TimeoutError('Reason dropdown not visible within bounded wait')
