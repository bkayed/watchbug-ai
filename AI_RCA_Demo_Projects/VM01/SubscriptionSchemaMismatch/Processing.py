def validate_schema(columns):
    if not {'customer_code','status'} <= set(columns): raise KeyError('Missing status column')
    return 'READY'
