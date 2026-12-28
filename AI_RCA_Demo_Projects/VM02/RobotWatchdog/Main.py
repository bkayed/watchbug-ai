import logging
from pathlib import Path
from Processing import success_rate


def main():
    logs = Path(__file__).resolve().parent / 'Logs'
    metrics_logs = logs / 'Metrics'
    metrics_logs.mkdir(parents=True, exist_ok=True)
    execution = logging.getLogger('watchdog.execution')
    metrics = logging.getLogger('watchdog.metrics')
    for logger, path in [(execution, logs / 'Execution.log'), (metrics, metrics_logs / 'Metrics.log')]:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(path, mode='w', encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s'))
        logger.addHandler(handler)
    execution.info('run_id=WD-DEMO-001 | Job started')
    statuses = []
    metrics.info('run_id=WD-DEMO-001 | No jobs found in synthetic reporting interval')
    try:
        rate = success_rate(statuses)
        execution.info('run_id=WD-DEMO-001 | Success rate: %s', rate)
        return 0
    except Exception:
        metrics.exception('run_id=WD-DEMO-001 | Metric calculation failed')
        execution.error('run_id=WD-DEMO-001 | Job failed during report generation')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
