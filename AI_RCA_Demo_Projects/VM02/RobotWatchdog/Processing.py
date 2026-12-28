def success_rate(statuses):
    """Return percent successful, or 0.0 when no jobs ran."""
    successful = sum(status == 'Successful' for status in statuses)
    return round(successful / len(statuses) * 100, 2)
