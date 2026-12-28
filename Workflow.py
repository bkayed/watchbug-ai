"""Shared Streamlit/CLI workflow; all decisions and evidence are persisted locally."""
# WATCHBUG_AGENT_ACTIVITY_V1
# WATCHBUG_COST_OPTIMIZATION_V1
import SmartAgent as _wb_smart
import KnowledgeBase as _wb_knowledge
import sqlite3
import AgentTrace as _wb_trace
import json, os, time, sys, subprocess, hashlib, difflib, uuid
from pathlib import Path
from datetime import datetime,timezone
import ClaudeAgent as agent
import ValidationEngine as validator
from DiagnosticTools import CAT, Diagnostics, file_hash
BASE=Path(__file__).resolve().parent; OUT=BASE/'Output'
def now(): return datetime.now(timezone.utc).isoformat()
def load(path,default=None):
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else default

def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True); tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf-8'); tmp.replace(path)
def scan():
    for script in ['Main.py','IncidentEngine.py']:
        r=subprocess.run([sys.executable,str(BASE/script)],cwd=BASE,capture_output=True,text=True,timeout=60)
        if r.returncode: raise RuntimeError(f'{script} failed: {r.stderr[-3000:]}')
    return load(OUT/'Incidents.json')
def current(): return load(OUT/'Incidents.json',{'incidents':[],'logs_read':0,'error_count':0,'warnings':[]})
def project(i):
    return next(p for p in load(OUT/'ProjectInventory.json')['projects'] if p['project_id']==i['project_id'])
def report_path(i): return OUT/'RCA_Reports'/(i['incident_id']+'.json')
def validation_path(i): return OUT/'Validation'/(i['incident_id']+'.json')
def get_report(i): return load(report_path(i))
def get_validation(i):
    r=report_path(i); v=load(validation_path(i))
    return v if v and r.exists() and v.get('report_hash')==file_hash(r) else None

def reference(i,p):
    """Deterministic demo baseline; no AI call. Answers never exposed as Claude tools."""
    c=CAT[i['project_id']]; session=agent.Investigation(i,p)
    session.call('get_incident',{}); session.call('list_source_files',{}); session.call('read_source_file',{'file_id':'root1/Processing.py'}); session.call('read_source_file',{'file_id':'root1/test_processing.py'})
    ev=[session.call(t,{}) for t in c['tools']]; changes=[]
    if c['patch']:
        answer=load(BASE/'ReferenceAnswers.json')[c['id']]; changes=[{'file_id':'root1/Processing.py','old_text':answer['old'],'new_text':answer['new']}]
    session.call('submit_resolution',{'category':c['category'],'confidence':'HIGH','root_cause':i['exception_message'] or c['stage'],'evidence':[c['rule_id']]+[e['tool']+': '+json.dumps(e['result']) for e in ev],'impact':'Synthetic workflow interrupted or business safeguard violated; no real customers affected.','recommendation':c['criterion'],'validation_plan':[c['criterion']],'changes':changes})
    return {**session.resolution,'tool_calls':session.audit,'tokens':{'input':0,'output':0},'model':'deterministic reference'}
@_wb_trace.trace_investigation
def investigate(i,mode,key=None,model=agent.MODEL,progress=None,feedback=None):
    p=project(i); start=time.monotonic()
    # Scope is enforced before API access. No arbitrary paths or remote actions.
    Diagnostics(i,p)
    if mode in ('SMART', 'LOCAL_ONLY'):
        r = _wb_smart.investigate(i,p,mode,key,model,progress=progress,feedback=feedback)
        mode = r.pop('execution_mode')
    elif mode=='LIVE_CLAUDE':
        from anthropic import Anthropic
        client=Anthropic(api_key=(key or os.environ.get('ANTHROPIC_API_KEY','')).strip(),timeout=90,max_retries=0)
        client.models.list() # fail early on bad credential; no project data sent here
        r=agent.investigate(client,model,i,p,feedback=feedback,progress=progress)
    elif mode=='REFERENCE': r=reference(i,p)
    else: raise ValueError('Unknown mode')
    r.update(incident_id=i['incident_id'],project_id=i['project_id'],project=i['project'],fingerprint=i['fingerprint'],mode=mode,generated_at=now(),duration_seconds=round(time.monotonic()-start,2))
    # Preserve old candidates and validations by attempt; new report invalidates old validation.
    old=get_report(i)
    if old:
        archive=OUT/'Attempts'/i['incident_id']/uuid.uuid4().hex
        save(archive/'report.json',old)
        if get_validation(i): save(archive/'validation.json',get_validation(i))
    save(report_path(i),r)
    try:
        _wb_knowledge.record_reuse(r,file_hash(report_path(i)))
    except (OSError,ValueError,KeyError,sqlite3.Error):
        print("Knowledge reuse audit could not be saved; candidate still requires review.",flush=True)
    return r

@_wb_trace.trace_review
def submit_review(i,reviewer,notes,decision,reviewed_hash,isolated=False):
    if not reviewer.strip() or not notes.strip(): raise ValueError('Reviewer and review notes required')
    r=get_report(i); path=report_path(i)
    if not r or file_hash(path)!=reviewed_hash: raise ValueError('Candidate changed; review again')
    # Capture source/test/contract identity for the reviewed candidate, independently of model output.
    knowledge_scope=None
    try:
        knowledge_scope=_wb_knowledge.scope_signature(i,project(i))
    except (OSError,ValueError,KeyError,TypeError):
        pass
    c=CAT[i['project_id']]; meta={'review_id':uuid.uuid4().hex,'incident_id':i['incident_id'],'project_id':i['project_id'],'reviewer':reviewer.strip(),'notes':notes.strip(),'decision':decision,'submitted_at':now(),'report_hash':reviewed_hash,'mode':r['mode']}
    save(OUT/'Reviews'/(meta['review_id']+'.json'),meta)
    if decision=='REJECT': result={'status':'REJECTED'}
    elif decision=='APPROVE_TEST':
        if not isolated or not c['patch'] or not r.get('patches'): raise ValueError('Requires reviewed patch in disposable offline environment')
        result=validator.validate(project(i),r,True)
    elif decision=='ACCEPT_DIAGNOSIS':
        if c['patch'] or r.get('patches'): raise ValueError('Only diagnosis-only cases')
        # Require reviewer sign-off plus expected classification and relevant evidence.
        seen={a['tool'] for a in r.get('tool_calls',[]) if 'result' in a}
        result={'status':'DIAGNOSIS_ACCEPTED' if r.get('category')==c['category'] and set(c['tools'])<=seen else 'DIAGNOSIS_NEEDS_EVIDENCE','expected_category':c['category'],'actual_category':r.get('category'),'missing_tools':sorted(set(c['tools'])-seen),'recovery_executed':False}
    else: raise ValueError('Unknown decision')
    result.update(meta); save(validation_path(i),result)
    try:
        _wb_knowledge.record_review(i,project(i),r,result,file_hash(path),knowledge_scope)
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error,SyntaxError):
        print("Knowledge storage unavailable; saved review remains authoritative.",flush=True)
    return result

def rows():
    result=[]
    for i in current()['incidents']:
        r=get_report(i) or {}; v=get_validation(i) or {}; c=CAT[i['project_id']]
        result.append({'Project':i['project_id'],'Scenario':c['name'],'Incident':i['incident_id'],'Expected category':c['category'],'Actual category':r.get('category',''),'Mode':r.get('mode',''),'Status':v.get('status',r.get('status','PENDING_RCA')),'Criteria':c['criterion'],'Reviewer':v.get('reviewer',''),'Review notes':v.get('notes',''),'Before':v.get('before',{}).get('passed'),'After':v.get('after',{}).get('passed'),'Seconds':r.get('duration_seconds'),'Rule':c['rule_id']})
    return result
