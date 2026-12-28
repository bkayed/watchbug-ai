def validate_age(hours):
    if hours > 24: raise ValueError('Suspension report is stale')
    return 'READY'
