"""Optional CLI; Streamlit is the primary review and validation interface."""
import argparse
import Workflow as w
from SetupDemo import setup
from DiagnosticTools import CAT
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--project',action='append',choices=CAT); p.add_argument('--fresh',action='store_true'); p.add_argument('--send-approved-data',action='store_true'); p.add_argument('--model',default=w.agent.MODEL); a=p.parse_args()
    if a.fresh or not (w.BASE/'Config.xlsx').exists(): setup()
    data=w.scan()
    for i in data['incidents']:
        if a.project and i['project_id'] not in a.project: continue
        if w.get_report(i): print(i['project_id'],'existing report reused'); continue
        try: r=w.investigate(i,'LIVE_CLAUDE' if a.send_approved_data else 'REFERENCE',model=a.model); print(i['project_id'],r['status'])
        except Exception as exc: print(type(exc).__name__,getattr(exc,'status_code','')); break
