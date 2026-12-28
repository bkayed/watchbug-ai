def remaining(rows):
    return [r for r in rows if r['status'] == 'UNPROCESSED']
