def start_driver(exists):
    if not exists: raise FileNotFoundError('Configured Edge WebDriver missing')
    return 'SESSION_READY'
