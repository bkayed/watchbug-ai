"""Reference smoke tests, not a live Claude benchmark. Run offline on disposable machine."""
import json
from pathlib import Path
import Workflow as w
from DiagnosticTools import CAT,file_hash
from SetupDemo import setup
if __name__=='__main__':
    setup(); data=w.scan(); results=[]
    assert len(data['incidents'])==16 and data['logs_read']==32 and not data['warnings']
    for i in data['incidents']:
        c=CAT[i['project_id']]; r=w.investigate(i,'REFERENCE'); result=w.submit_review(i,'Automated reference smoke test','Reference evidence check; not a human approval','APPROVE_TEST' if c['patch'] else 'ACCEPT_DIAGNOSIS',file_hash(w.report_path(i)),True)
        results.append({'id':c['id'],'category':r['category'],'status':result['status'],'before':result.get('before',{}).get('passed'),'after':result.get('after',{}).get('passed'),'tools':[a['tool'] for a in r['tool_calls']]})
        print(c['id'],result['status'],flush=True)
        assert result['status'] in ('FIX_VALIDATED','DIAGNOSIS_ACCEPTED')
    w.save(w.BASE/'Reference_Test_Results.json',{'mode':'REFERENCE_ONLY','scenarios':results,'logs':data['logs_read'],'incidents':len(results),'warnings':len(data['warnings'])})
