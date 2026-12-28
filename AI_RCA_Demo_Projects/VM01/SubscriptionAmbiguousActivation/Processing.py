def reconcile(submitted, confirmed):
    if submitted and confirmed is None: raise ConnectionError('Connection lost after submit; activation outcome unknown')
    return 'CONFIRMED' if confirmed else 'PENDING'
