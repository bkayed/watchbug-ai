def route(domain):
    if domain == 'mobile': return 'Queue A'
    if domain == 'net': return 'Queue A'
    raise ValueError('Unknown domain')
