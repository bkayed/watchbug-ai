import logging
from pathlib import Path
from Processing import classify_incident


def main():
    logs = Path(__file__).resolve().parent / 'Logs'
    logs.mkdir(exist_ok=True)
    execution = logging.getLogger('bulkfault.execution')
    network = logging.getLogger('bulkfault.network')
    for logger, name in [(execution, 'Execution.log'), (network, 'Network.log')]:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(logs / name, mode='w', encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s'))
        logger.addHandler(handler)
    execution.info('run_id=BF-DEMO-001 | Job started')
    record = {'segment_id': 'DEMO-PON-01', 'affected_customers': 45}
    network.info('run_id=BF-DEMO-001 | Synthetic incident received; fields=%s', sorted(record))
    try:
        severity = classify_incident(record)
        execution.info('run_id=BF-DEMO-001 | Severity: %s', severity)
        return 0
    except Exception:
        network.exception('run_id=BF-DEMO-001 | Incident classification failed')
        execution.error('run_id=BF-DEMO-001 | Job failed during classification')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
