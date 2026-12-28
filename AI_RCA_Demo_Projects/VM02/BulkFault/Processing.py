def severity_for_count(affected_count):
    """Classify affected customers using the demo threshold rules."""
    if affected_count >= 113:
        return 'Critical'
    if affected_count >= 33:
        return 'Major'
    return 'Minor'


def classify_incident(record):
    """Input contract: record contains segment_id and affected_customers."""
    return severity_for_count(record['affected_customer'])
