import logging
from pathlib import Path
from Processing import total_payments


def main():
    logs = Path(__file__).resolve().parent / 'Logs'
    logs.mkdir(exist_ok=True)
    execution = logging.getLogger('subscription.execution')
    processing = logging.getLogger('subscription.processing')
    for logger, name in [(execution, 'Execution.log'), (processing, 'Processing.log')]:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(logs / name, mode='w', encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s'))
        logger.addHandler(handler)
    execution.info('run_id=RET-DEMO-001 | Job started')
    payments = [{'customer': 'DEMO-001', 'amount': '12.50'}, {'customer': 'DEMO-002', 'amount': None}, {'customer': 'DEMO-003', 'amount': '7.50'}]
    processing.info('run_id=RET-DEMO-001 | Loaded %s synthetic payment records', len(payments))
    try:
        total = total_payments(payments)
        execution.info('run_id=RET-DEMO-001 | Total: %s', total)
        return 0
    except Exception:
        processing.exception('run_id=RET-DEMO-001 | Payment calculation failed')
        execution.error('run_id=RET-DEMO-001 | Job failed during payment calculation')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
