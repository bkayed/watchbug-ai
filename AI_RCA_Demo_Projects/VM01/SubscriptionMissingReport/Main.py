"""Synthetic Subscription case D008. No browser, network, real data or DemoPortal actions."""
import logging
from pathlib import Path
from uuid import uuid4
from Processing import validate_inputs


def main():
    folder = Path(__file__).resolve().parent / 'Logs'
    folder.mkdir(exist_ok=True)
    execution = logging.getLogger('subscription.execution')
    stage = logging.getLogger('subscription.stage')
    for logger, name in [(execution, 'Execution.log'), (stage, 'Stage.log')]:
        logger.setLevel(logging.INFO)
        handler = logging.FileHandler(folder / name, mode='w', encoding='utf-8')
        handler.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s'))
        logger.addHandler(handler)
    run = 'run_id=RET-D008-' + uuid4().hex[:12]
    execution.info('%s | Synthetic subscription workflow started', run)
    stage.info('%s | %s', run, 'Synthetic input inventory | discount available=True | current Net suspension report available=False')
    try:
        decision = validate_inputs(True, False)
        execution.info('%s | Simulated decision: %s', run, decision)
        return 0
    except Exception:
        stage.exception('%s | Processing stage failed', run)
        execution.error('%s | Processing stopped; no activation or discount update performed', run)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
