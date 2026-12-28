"""Phase 2: read Phase 1 inventory, parse logs, correlate and persist incidents.
No network calls or changes to monitored source files. Python 3.8+.
"""
import argparse
from collections import defaultdict
from datetime import datetime
import hashlib
import json
import logging
from pathlib import Path
import re
import sqlite3

BASE = Path(__file__).resolve().parent
HEADER = re.compile(r'^(?P<timestamp>\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}(?:[,.]\d+)?)\s*\|\s*(?P<level>DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL|FATAL)\s*\|\s*(?P<body>.*)$', re.I)
RUN = re.compile(r'\brun_id\s*=\s*([^\s|,]+)', re.I)
EXCEPTION = re.compile(r'^\s*(?P<type>(?:[\w]+\.)*[\w]*(?:Error|Exception|Interrupt|Exit)|(?:[\w]+\.)*ExceptionGroup|Exception)(?::\s*(?P<message>.*))?\s*$')
FRAME = re.compile(r'^\s*File "(?P<file>[^\"]+)", line (?P<line>\d+)(?:, in (?P<function>.*))?\s*$')
LEVELS = {'ERROR', 'CRITICAL', 'FATAL'}
MAX_BYTES = 10 * 1024 * 1024
CORRELATION_GAP_SECONDS = 60
log = logging.getLogger('IncidentEngine')


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode('utf-8')).hexdigest()


def parse_timestamp(value):
    return datetime.fromisoformat(value.replace(',', '.'))


def parse_log(project, path):
    """Read a bounded snapshot; retain multiline traceback and line numbers."""
    path = Path(path)
    with path.open('rb') as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('Log exceeds 10 MiB POC limit; use a smaller log or rotated segment')
    if raw.startswith((b'\xff\xfe', b'\xfe\xff')):
        content = raw.decode('utf-16')
    else:
        content = raw.decode('utf-8-sig', errors='replace')
    records = []
    current = None

    def finish(record):
        if record is None or record['level'] not in LEVELS:
            return
        raw_trace = record.pop('continuation')
        trace = '\n'.join(raw_trace).strip('\n')
        exceptions = [m.groupdict() for line in raw_trace for m in [EXCEPTION.match(line)] if m]
        frames = [dict(m.groupdict(), line=int(m.group('line'))) for line in raw_trace for m in [FRAME.match(line)] if m]
        exc = exceptions[-1] if exceptions else None
        record.update(traceback=trace, exception_type=exc['type'] if exc else None,
                      exception_message=(exc['message'] or '') if exc else None,
                      frames=frames, fault_location=frames[-1] if frames else None)
        record['event_id'] = digest(record['project_id'], record['log_path'], record['line_number'], record['timestamp'], record['message'], trace)
        records.append(record)

    for number, line in enumerate(content.splitlines(), 1):
        match = HEADER.match(line)
        if match:
            finish(current)
            level = match.group('level').upper()
            body = match.group('body')
            run = RUN.search(body)
            parts = body.split(' | ')
            current = dict(project_id=project['project_id'], project=project['project'], vm=project['vm'],
                           log_path=str(path), line_number=number, timestamp=parse_timestamp(match.group('timestamp')).isoformat(),
                           level=level, run_id=run.group(1) if run else None,
                           logger=parts[0] if len(parts) > 1 else None,
                           message=parts[-1], continuation=[])
        elif current is not None:
            current['continuation'].append(line)
    finish(current)
    if content.strip() and not any(HEADER.match(line) for line in content.splitlines()):
        raise ValueError('Unsupported log format: expected timestamp | level | message')
    return records


def incident_signature(event):
    location = event['fault_location'] or {}
    filename = re.split(r'[\\/]', location.get('file', ''))[-1].lower()
    # Stable across runs, deliberately independent of timestamp and line number.
    return digest(event['project_id'], event['exception_type'] or 'LOG_ERROR',
                  filename, location.get('function'), event['exception_message'] or event['message'])[:20]


def correlate(events):
    buckets = defaultdict(list)
    for event in events:
        # No run ID -> do not guess that unrelated errors belong to one execution.
        key = (event['project_id'], event['run_id'] or event['event_id'])
        buckets[key].append(event)
    incidents = []
    for bucket in buckets.values():
        groups = []
        for event in sorted(bucket, key=lambda e: (e['timestamp'], e['event_id'])):
            if not groups or (parse_timestamp(event['timestamp']) - parse_timestamp(groups[-1][-1]['timestamp'])).total_seconds() > CORRELATION_GAP_SECONDS:
                groups.append([])
            groups[-1].append(event)
        for group in groups:
            primary = max(group, key=lambda e: (bool(e['exception_type']), len(e['frames']), len(e['traceback'])))
            incidents.append(dict(incident_id=digest(sorted(e['event_id'] for e in group))[:24],
                fingerprint=incident_signature(primary), project_id=primary['project_id'], project=primary['project'],
                vm=primary['vm'], run_id=primary['run_id'], first_seen=group[0]['timestamp'], last_seen=group[-1]['timestamp'],
                error_count=len(group), log_count=len({e['log_path'] for e in group}),
                exception_type=primary['exception_type'], exception_message=primary['exception_message'],
                fault_location=primary['fault_location'], primary_event_id=primary['event_id'],
                exception_types=sorted({e['exception_type'] for e in group if e['exception_type']}),
                status='PENDING_RCA', events=group))
    return sorted(incidents, key=lambda i: (i['project_id'], i['first_seen']))


def save_database(path, incidents):
    with sqlite3.connect(str(path)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS incidents (incident_id TEXT PRIMARY KEY, fingerprint TEXT, project_id TEXT, first_seen TEXT, status TEXT, evidence_json TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS error_events (event_id TEXT PRIMARY KEY, project_id TEXT, timestamp TEXT, evidence_json TEXT)')
        for incident in incidents:
            db.execute('INSERT OR IGNORE INTO incidents VALUES (?, ?, ?, ?, ?, ?)',
                       (incident['incident_id'], incident['fingerprint'], incident['project_id'], incident['first_seen'], incident['status'], json.dumps(incident, ensure_ascii=False)))
            for event in incident['events']:
                db.execute('INSERT OR IGNORE INTO error_events VALUES (?, ?, ?, ?)',
                           (event['event_id'], event['project_id'], event['timestamp'], json.dumps(event, ensure_ascii=False)))
        return db.execute('SELECT COUNT(*) FROM incidents').fetchone()[0], db.execute('SELECT COUNT(*) FROM error_events').fetchone()[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', type=Path, default=BASE / 'Output' / 'ProjectInventory.json')
    parser.add_argument('--output', type=Path, default=BASE / 'Output')
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format='%(asctime)s | %(levelname)s | %(message)s')
    inventory = json.loads(args.inventory.read_text(encoding='utf-8-sig'))
    args.output.mkdir(parents=True, exist_ok=True)
    events, warnings = [], []
    read_count = 0
    for project in inventory['projects']:
        if project.get('status') != 'OK':
            warnings.append({'project_id': project['project_id'], 'warning': 'Collector status: ' + str(project.get('status'))})
        for entry in project['logs']:
            try:
                events.extend(parse_log(project, entry['path']))
                read_count += 1
            except (OSError, ValueError, UnicodeError) as exc:
                warnings.append({'project_id': project['project_id'], 'path': entry['path'], 'warning': str(exc)})
                log.warning('%s | %s', entry['path'], exc)
    # Prevent duplicate inventory entries from inflating counts.
    events = list({e['event_id']: e for e in events}.values())
    incidents = correlate(events)
    db_path = args.output / 'Incidents.db'
    history_incidents, history_events = save_database(db_path, incidents)
    report = dict(generated_at=datetime.now().isoformat(), inventory_scanned_at=inventory.get('scanned_at'),
                  project_count=len(inventory['projects']), logs_read=read_count, error_count=len(events),
                  incident_count=len(incidents), history_incident_count=history_incidents, history_error_count=history_events,
                  warnings=warnings, incidents=incidents)
    target = args.output / 'Incidents.json'
    temp = target.with_suffix('.tmp')
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    temp.replace(target)
    for incident in incidents:
        log.info('%s | %s | %s | errors: %d | logs: %d | %s', incident['project_id'], incident['project'],
                 incident['exception_type'] or 'Unclassified log error', incident['error_count'], incident['log_count'], incident['status'])
    log.info('Projects: %d | Logs read: %d | Errors: %d | Incidents: %d | Warnings: %d', report['project_count'], read_count, len(events), len(incidents), len(warnings))
    log.info('History: %d incidents | %d errors | Report: %s', history_incidents, history_events, target)
    return 1 if warnings else 0


if __name__ == '__main__':
    raise SystemExit(main())
