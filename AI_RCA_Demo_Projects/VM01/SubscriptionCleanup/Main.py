import logging
from pathlib import Path
from uuid import uuid4
import Processing as P
def main():
    logs=Path(__file__).resolve().parent/'Logs'
    logs.mkdir(exist_ok=True)
    a=logging.getLogger('execution'); b=logging.getLogger('stage')
    for logger,name in [(a,'Execution.log'),(b,'Stage.log')]:
        logger.setLevel(logging.INFO)
        h=logging.FileHandler(logs/name,mode='w',encoding='utf-8'); h.setFormatter(logging.Formatter('%(asctime)s | %(levelname)s | %(name)s | %(message)s')); logger.addHandler(h)
    run='run_id=' + uuid4().hex
    a.info('%s | Synthetic process started',run)
    try:
        assert len(P.remaining([{'status':'TECHNICAL_FAILURE'}])) == 1, 'Pending customer lost'
        a.info('%s | Completed',run)
        return 0
    except Exception:
        b.exception('%s | Stage failed',run)
        a.error('%s | Stopped before real operations; synthetic only',run)
        return 1
if __name__=='__main__': raise SystemExit(main())
