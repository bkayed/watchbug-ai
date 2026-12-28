"""Synthetic Example Subscription NET scenario.
Business contract for this demo:
BR01: DemoPortal input contains unique eligible customer codes.
BR02: DemoPortal Total, Success and Failed count records, not customers.
A single customer can have multiple records. A valid summary satisfies
Total = Success + Failed; counts must be nonnegative.
BR03: No successful records means skip activation.
This fixture exercises all-success and all-failed batches only;
READY_FOR_REACTIVATION means a simulated decision, not actual activation.
"""
import logging
from pathlib import Path
from uuid import uuid4
from Processing import plan_reactivation


def main():
    logs = Path(__file__).resolve().parent / 'Logs'
    logs.mkdir(exist_ok=True)
    execution = logging.getLogger('subscription.execution')
    amom = logging.getLogger('subscription.amom')
    for logger, name in [(execution, 'Execution.log'), (amom, 'DemoPortal.log')]:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(logs / name, mode='w', encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s'))
        logger.addHandler(handler)
    run = 'run_id=RET-BR-' + uuid4().hex[:12]
    execution.info('%s | NET Queue B simulation started', run)
    uploaded = ['SYNTH-NET-001']
    amom.info('%s | DemoPortal2.txt unique customers: %s', run, len(uploaded))
    amom.info('%s | DemoPortal summary Total: 2 | Success: 2 | Failed: 0', run)
    try:
        status = plan_reactivation(uploaded, 2, 2, 0)
        execution.info('%s | Simulated decision: %s', run, status)
        return 0
    except Exception:
        amom.exception('%s | Reactivation decision failed before Execute/Activate', run)
        execution.error('%s | NET process failed; no activation or discount update performed', run)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
