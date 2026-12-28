"""WatchBug AI — focused developer workflow, using the existing synthetic POC backend."""
# WATCHBUG_AGENT_ACTIVITY_V1
# WATCHBUG_COST_OPTIMIZATION_V1
import CostUI as _wb_cost_ui
import AgentActivity as _wb_activity_ui
import csv
import io
import json
import os
from collections import Counter
from pathlib import Path
from datetime import datetime

import streamlit as st
import Workflow as w
import RealLogAgent as real
from DiagnosticTools import CAT, DESCRIPTIONS, file_hash
from SetupDemo import setup



st.set_page_config(page_title='WatchBug AI', page_icon='🐞', layout='wide')
st.markdown('''<style>
.block-container {max-width:1200px;padding-top:2rem;}
[data-testid="stMetric"] {background:white;border:1px solid #e1e5eb;border-radius:10px;padding:12px;}
[data-testid="stMetricValue"] {font-size:1.7rem;}
h1,h2,h3 {letter-spacing:-.035em;}
.stButton button,.stDownloadButton button {border-radius:8px;font-weight:600;}
</style>''',unsafe_allow_html=True)
GOOD = {
    'FIX_VALIDATED',
    'DIAGNOSIS_ACCEPTED',
    'LOCATOR_REPAIRED',
    'ALREADY_VALID'
}
LABEL = {'PENDING_RCA':'New','FIX_PROPOSED':'Review fix','RCA_COMPLETE':'Review diagnosis','FIX_VALIDATED':'Validated','DIAGNOSIS_ACCEPTED':'Diagnosis accepted','VALIDATION_FAILED':'Tests failed','DIAGNOSIS_NEEDS_EVIDENCE':'Evidence needed','REJECTED':'Rejected'}
LABEL.update({'LOCATOR_REPAIRED':'Locator repaired','ALREADY_VALID':'Locator verified',
              'REPAIR_PROPOSED':'Review locator repair','METADATA_APPROVAL_REQUIRED':'Awaiting approval',
              'REPAIR_FAILED':'Repair failed','REVIEW_REQUIRED':'Review required',
              'SOURCE_CHANGED_REVIEW_REQUIRED':'Source changed — review required',
              'ROLLED_BACK':'Repair rolled back'})
LABEL.update({'PRODUCTION_RCA_COMPLETE':'RCA complete — not repaired'})
MODE = {'REFERENCE':'Offline reference','LIVE_CLAUDE':'Live Claude','LOCAL_CHECK':'Local check','':'Not investigated'}
MODE.update(_wb_cost_ui.MODES)

def status(s, v=None):
    if s == 'DIAGNOSIS_NEEDS_EVIDENCE' and v:
        mismatch = (
            v.get('expected_category') !=
            v.get('actual_category')
        )
        missing = bool(v.get('missing_tools'))

        if mismatch and missing:
            return 'Classification & evidence mismatch'
        if mismatch:
            return 'Classification mismatch'
        if missing:
            return 'Missing diagnostic checks'

        return 'Diagnosis not accepted'

    return LABEL.get(s, s)

def provenance(s): return MODE.get(s,s)
def as_json(x): return json.dumps(x,indent=2,ensure_ascii=False)
def as_csv(rows):
    if not rows: return ''
    out=io.StringIO(); writer=csv.DictWriter(out,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows); return out.getvalue()
def notify(kind,text): st.session_state['wb_notice']=(kind,text)
def error_text(exc): return f'{type(exc).__name__}' + (f' (HTTP {exc.status_code})' if getattr(exc,'status_code',None) else '') + '. Check credentials or configuration.'
_wb_original_error_text = error_text
def error_text(exc):
    if type(exc).__name__ in ('NeedsClaude','BudgetExceeded'): return str(exc)
    return _wb_original_error_text(exc)
def next_pending(rows):
    waiting=[r['Incident'] for r in rows if r['Status'] not in GOOD and r['Status'] != 'PRODUCTION_RCA_COMPLETE']
    if waiting: st.session_state['wb_incident']=waiting[0]

def investigate(i,feedback=None):
    with st.status('Investigating…',expanded=True) as activity:
        lines=[]; placeholder=st.empty()
        def progress(tool):
            lines.append(tool); placeholder.code('\n'.join(lines),language='text')
        try: _wb_activity_ui.run_investigation(w.investigate, i,mode,key,model,progress=progress,feedback=feedback)
        except Exception as exc:
            activity.update(label='Investigation failed',state='error'); st.error(error_text(exc)); return
        activity.update(label='Investigation complete',state='complete')
    notify('success','Investigation saved. Review the result below.'); st.rerun()

with st.sidebar:
    st.markdown('## Watch<span style="color:#FF7900">Bug</span> AI',unsafe_allow_html=True)
    page = st.radio(
    'Workspace',
    ['Overview', 'Incidents', 'Agent Activity', 'Knowledge Center', 'Coverage'],
    format_func=lambda x: ('Agent Activity' if x == 'Agent Activity' else ({'Overview':'Executive Overview','Incidents':'Incident Management','Coverage':'Validation Results','Knowledge Center':'Knowledge Center'}[x])),
    label_visibility='collapsed',
    key='wb_page'
)
    st.divider()
    mode=st.radio('Investigation mode',['REFERENCE','LIVE_CLAUDE','SMART','LOCAL_ONLY'],format_func=provenance,key='wb_mode')
    key=None; model=os.getenv('ANTHROPIC_MODEL',w.agent.MODEL); authorized=True
    if mode in ('LIVE_CLAUDE','SMART'):
        key=st.text_input('Claude API key',type='password',key='wb_key',placeholder='Or use environment variable')
        authorized=st.checkbox('Allow sending synthetic evidence to Claude',key='wb_consent')
        with st.expander('AI settings'):
            model=st.text_input('Model',value=model,key='wb_model')
    if mode == 'LOCAL_ONLY': st.caption('No Claude requests. Local diagnostics and exact validated knowledge only.')
    if st.button('Scan logs',use_container_width=True):
        try:
            with st.spinner('Scanning demo logs…'): w.scan()
            notify('success','Demo scan completed.'); st.rerun()
        except Exception as exc: st.error(str(exc))
    with st.expander('Demo settings'):
        st.caption('Creates new synthetic incidents; keeps previous reports.')
        consent=st.checkbox('Create new demo batch',key='wb_new_consent')
        if st.button('Generate & scan',disabled=not consent):
            try:
                with st.spinner('Generating…'): setup(); w.scan()
                notify('success','New demo batch ready.'); st.rerun()
            except Exception as exc: st.error(str(exc))
    st.caption('Demo repairs + production read-only RCA')

if 'wb_notice' in st.session_state:
    kind,text=st.session_state.pop('wb_notice'); getattr(st,kind)(text)


summary = w.current()
# The retired synthetic D017 must not be routed to the ordinary RCA engine.
rows = []
for i in summary.get('incidents', []):
    pid = i.get('project_id')
    if pid == 'D017' or pid not in CAT:
        continue
    c = CAT[pid]; r = w.get_report(i) or {}; v = w.get_validation(i) or {}
    rows.append({'Project':pid,'Scenario':c['name'],'Incident':i['incident_id'],
        'Expected category':c['category'],'Actual category':r.get('category',''),
        'Mode':r.get('mode',''),'Status':v.get('status',r.get('status','PENDING_RCA')),
        'Criteria':c['criterion'],'Reviewer':v.get('reviewer',''),'Review notes':v.get('notes',''),
        'Before':(v.get('before') or {}).get('passed'),'After':(v.get('after') or {}).get('passed'),
        'Seconds':r.get('duration_seconds'),'Rule':c['rule_id']})
valid_ids = {r['Incident'] for r in rows}
incidents = [i for i in summary.get('incidents', []) if i['incident_id'] in valid_ids]
active_locator_report = {}  # Private live-locator experiment is not distributed.

real_incidents = st.session_state.setdefault('wb_real_incidents', {})
for real_id, item in real_incidents.items():
    report = item.get('report') or {}
    rows.append({'Project':item['project'], 'Scenario':'Production log — read only', 'Incident':real_id,
        'Expected category':'Not predefined','Actual category':report.get('category',''),
        'Mode':report.get('mode',''),'Status':report.get('status','PENDING_RCA'),
        'Criteria':'Evidence-based RCA only; no repair or tests','Reviewer':'','Review notes':'',
        'Before':None,'After':None,'Seconds':report.get('duration_seconds'),'Rule':'PROD-READ-ONLY'})

by_id = {i['incident_id']: i for i in incidents}
lookup = {r['Incident']: r for r in rows}
counts = Counter(r['Status'] for r in rows)
DISPLAY_CAT = CAT
if page == 'Overview':
    from ExecutiveOverview import render_overview
    render_overview(rows, DISPLAY_CAT, status, GOOD)
    st.stop()
if page == 'Agent Activity':
    _wb_activity_ui.render_page(rows, incidents, w, active_locator_report, real_incidents)
    st.stop()

if page == 'Knowledge Center':
    import KnowledgeUI
    KnowledgeUI.render_page()
    st.stop()

if page=='Coverage':
    st.title('Validation Results')
    a,b,c=st.columns(3); a.metric('Scenarios',len(DISPLAY_CAT)); b.metric('Live accepted',sum(r['Mode']=='LIVE_CLAUDE' and r['Status'] in GOOD for r in rows if not r['Incident'].startswith('REAL-'))); c.metric('Reference accepted',sum(r['Mode']=='REFERENCE' and r['Status'] in GOOD for r in rows))
    coverage=[]
    for pid,c in DISPLAY_CAT.items():
        matches=[r for r in rows if r['Project']==pid and not r['Incident'].startswith('REAL-')] or [{}]
        for r in matches: coverage.append({'Project':pid,'Scenario':c['name'],'Status':status(r.get('Status','Not scanned')),'Mode':provenance(r.get('Mode','')),'Expected category':c['category'],'Actual category':r.get('Actual category',''),'Rule':c['rule_id'],'Success criterion':c['criterion'],'Reviewer':r.get('Reviewer','')})
    st.dataframe(coverage,hide_index=True,use_container_width=True)
    a,b=st.columns(2)
    a.download_button('Export tracker (CSV)',as_csv(rows),file_name='WatchBug_Validation_Tracker.csv',mime='text/csv',use_container_width=True)
    b.download_button('Export evidence (JSON)',as_json([{'incident':i,'report':w.get_report(i),'validation':w.get_validation(i)} for i in incidents]),file_name='WatchBug_Evidence.json',mime='application/json',use_container_width=True)
    if real_incidents:
        st.markdown('**Production investigations — separate from demo validation coverage**')
        st.dataframe([r for r in rows if r['Incident'].startswith('REAL-')], hide_index=True,use_container_width=True)
        st.download_button('Export production RCA reports (JSON)',as_json([{'incident_id':rid,'project':item['project'],'report':item['report']} for rid,item in real_incidents.items() if item.get('report')]),file_name='Production_RCA.json',mime='application/json')
    with st.expander('Diagnostic toolbox'):
        for name,desc in DESCRIPTIONS.items(): st.markdown(f'**`{name}()`** — {desc}')
    st.stop()

st.title('Incident Management')
with st.expander('Add real production log — read only'):
    st.caption('Raw logs stay in this Streamlit session. No code, tests or repairs are accessed.')
    project = st.text_input('Production project label', key='wb_real_project', placeholder='P001 — Example automation')
    source = st.radio('Log source', ['Upload file', 'Approved shared folder'], horizontal=True, key='wb_real_source')
    uploaded = None; selected_log = None
    if source == 'Upload file':
        uploaded = st.file_uploader('Existing log', type=['log','txt'], key='wb_real_upload')
    else:
        try:
            if not os.getenv('WATCHBUG_LOG_ROOT'):
                st.info('Set WATCHBUG_LOG_ROOT to an approved read-only log folder before launching Streamlit.')
            else:
                names = real.list_logs()
                if names:
                    selected_log = st.selectbox('Log file', names, key='wb_real_file')
                else:
                    st.info('No .log or .txt files in the configured folder.')
        except (OSError, ValueError) as exc:
            st.error('Cannot access configured log folder: ' + type(exc).__name__)
    if st.button('Add incident', disabled=not project.strip() or (uploaded is None and not selected_log), key='wb_real_add'):
        try:
            if uploaded is not None:
                data = uploaded.getvalue(); truncated = len(data) > real.MAX_BYTES
                name = Path(uploaded.name).name
            else:
                data, truncated = real.read_log(selected_log); name = selected_log
            new = real.make_incident(project, name, data, truncated)
            if new['incident_id'] not in real_incidents:
                if len(real_incidents) >= real.MAX_INCIDENTS:
                    raise ValueError('Session incident limit reached. Export results and start a new session.')
                real_incidents[new['incident_id']] = new
            st.session_state['wb_incident'] = new['incident_id']
            st.rerun()
        except (OSError, ValueError) as exc:
            st.error(str(exc))

a,b,c,d=st.columns(4)
a.metric('Projects', len({r['Project'] for r in rows})); b.metric('Open',len(rows)-sum(counts[s] for s in GOOD)); c.metric('Fixes validated',counts['FIX_VALIDATED'] + counts['LOCATOR_REPAIRED']); d.metric('Diagnoses accepted',counts['DIAGNOSIS_ACCEPTED'])
st.caption(f"Production RCA complete: {counts['PRODUCTION_RCA_COMPLETE']} (not repaired)")
if summary.get('warnings'): st.warning(f"Scan warnings: {len(summary['warnings'])}")
if not rows:
    st.info('Click Scan logs to start. If no demo data exists, use Demo settings.'); st.stop()

with st.expander('Incident queue'):
    st.dataframe([{'Project':r['Project'],'Scenario':r['Scenario'],'Status':status(r['Status']),'Mode':provenance(r['Mode'])} for r in rows],hide_index=True,use_container_width=True)
    st.button('Select next open incident',on_click=next_pending,args=(rows,))
    if st.checkbox('Batch investigation',key='wb_batch'):
        pending=[i['incident_id'] for i in incidents if not w.get_report(i)]
        selected=st.multiselect('New incidents',pending,format_func=lambda x:lookup[x]['Project']+' — '+lookup[x]['Scenario'])
        if st.button('Investigate selected',disabled=not selected or not authorized):
            done=0; failed=False
            for iid in selected:
                try:
                    with st.spinner('Investigating '+lookup[iid]['Project']): _wb_activity_ui.run_investigation(w.investigate, by_id[iid],mode,key,model)
                    done+=1
                except Exception as exc:
                    failed=True; st.error(error_text(exc)); break
            if not failed: notify('success',f'{done} investigations saved.'); st.rerun()

options = list(lookup)
if st.session_state.get('wb_incident') not in options:
    st.session_state['wb_incident']=next((r['Incident'] for r in rows if r['Status'] not in GOOD),options[0])
iid=st.selectbox('Select incident',options,key='wb_incident',format_func=lambda x:lookup[x]['Project']+' · '+lookup[x]['Scenario']+' — '+status(lookup[x]['Status']))
if iid in real_incidents:
    item = real_incidents[iid]
    st.subheader(item['project'] + ' · Production log investigation')
    st.caption('READ_ONLY · ' + item['filename'] + ' · No production code access')
    if item['truncated']:
        st.warning('Only the last 256 KiB of the log were loaded; earlier context is unavailable.')
    st.metric('Potential error lines in loaded portion', item['error_lines'])
    with st.expander('Local raw log preview'):
        st.code(item['text'][-30000:], language='text')
    st.info('Review and remove customer data, credentials, tokens and confidential details before sending any excerpt. Only the approved text below goes to the API; the project label and filename stay local.')
    with st.form('wb_real_form_' + iid):
        evidence = st.text_area('Evidence to send to Claude (editable)', value=item['excerpt'], height=250, max_chars=real.MAX_EVIDENCE)
        permission = st.checkbox('My organization approves this model/API and this exact sanitized evidence for AI analysis.')
        submit = st.form_submit_button('Run read-only investigation', type='primary', disabled=mode!='LIVE_CLAUDE')
    if mode != 'LIVE_CLAUDE':
        st.caption('Select Live Claude in the sidebar to investigate.')
    if submit:
        if not permission or not evidence.strip():
            st.error('Review the evidence and confirm organizational approval first.')
        else:
            try:
                with st.spinner('Analyzing approved log excerpt…'):
                    item['report'] = _wb_activity_ui.run_production(real.investigate, item, evidence, permission, key, model)
                notify('success','Production RCA saved in this session. No repair executed.'); st.rerun()
            except Exception as exc:
                st.error('RCA failed: ' + error_text(exc))
    report = item.get('report')
    if report:
        st.success('RCA complete — no repair or tests executed')
        a,b,c = st.columns(3)
        a.metric('Category', report['category']); b.metric('Confidence',report['confidence']); c.metric('Seconds',report['duration_seconds'])
        for label, field in [('Failure summary','summary'),('Root cause','root_cause'),('Business impact','impact')]:
            st.markdown('**'+label+'**'); st.text(report[field])
        for label, field in [('Supporting evidence','evidence'),('Recommended solution','recommendation'),('Additional evidence / checks','additional_evidence')]:
            st.markdown('**'+label+'**')
            for n,line in enumerate(report[field],1): st.text(f'{n}. {line}')
        st.download_button('Download local RCA report',as_json(report),file_name=iid+'_RCA.json',mime='application/json')
        st.caption('Report stays in this session unless downloaded. No repair has been validated.')
    st.stop()

i=by_id[iid]; c=CAT[i['project_id']]; r=w.get_report(i); v=w.get_validation(i); s=(v or r or {}).get('status','PENDING_RCA')
st.subheader(i['project_id']+' · '+c['stage'])
st.caption('VM '+str(i.get('vm','—'))+'  ·  '+status(s)+('  ·  '+provenance(r.get('mode','')) if r else ''))

# The visible workflow is sequential. Detailed evidence is always accessible but collapsed.
steps=['1  Investigate','2  Review','3  Validate']; active=0 if not r else 2 if v else 1
for n,col in enumerate(st.columns(3)):
    col.markdown(('**'+steps[n]+'**') if n==active else ('✓ '+steps[n] if n<active else steps[n]))
with st.expander('Failure logs & business rule'):
    st.write(i.get('exception_type','')); st.write(i.get('exception_message',''))
    st.markdown('**'+c['rule_id']+' · Draft business requirement**'); st.write(c['rule']); st.write(c['criterion'])
    for e in i.get('events',[]):
        st.caption(Path(str(e.get('log_path','')).replace('\\','/')).name); st.code(e.get('message',''),language='text')
        if e.get('traceback'): st.code(e['traceback'],language='text')
    if st.checkbox('Raw evidence',key='wb_raw_'+iid): st.json(i)
if r: _wb_cost_ui.render_summary(r)
if not r:
    st.error(str(i.get('exception_type','Error'))+': '+str(i.get('exception_message','')))
    if st.button('Run investigation',type='primary',disabled=not authorized,use_container_width=True): investigate(i)
    if not authorized: st.caption('Authorize synthetic evidence in the sidebar to continue.')
    st.stop()

with st.container(border=True):
    a,b,c1=st.columns(3); a.metric('Category',r.get('category','—')); b.metric('Confidence',r.get('confidence','—')); c1.metric('Tools used',len(r.get('tool_calls',[])))
    st.markdown('**Root cause**'); st.write(r.get('root_cause',''))
    st.markdown("### Recommended solution")

    st.markdown(r.get("recommendation", ""))

    with st.expander("How to verify the solution"):
        plan = r.get("validation_plan", [])
        if isinstance(plan, str):
            st.markdown(plan)
        else:
            for step in plan:
                st.markdown(f"- {step}")

    if i.get("project_id") in ("D005", "D011"):
        st.link_button(
            "Download Edge WebDriver",
            "https://developer.microsoft.com/en-us/microsoft-edge/tools/webdriver/",
            use_container_width=True
        )
    with st.expander('Business impact & supporting evidence'):
        st.write(r.get('impact','')); st.write(r.get('evidence',[])); st.write(r.get('validation_plan',[])); st.write(c['criterion'])
    with st.expander('AI tool activity'):
        for t in r.get('tool_calls',[]):
            st.markdown('**'+t['tool']+'**'); val=t.get('result')
            if val is not None: st.json(val)
        tokens=r.get('tokens',{}); st.caption(f"{r.get('duration_seconds','—')} seconds · {sum(tokens.get(k,0) for k in ('input','output'))} tokens")
    if r.get('patches'):
        st.markdown('**Proposed code change**')
        for p in r['patches']:
            st.caption(p['file_id']); st.code(p['diff'],language='diff')
            with st.expander('Full proposed source · '+p['file_id']): st.code(p.get('proposed_source',''),language='python')
    else: st.info('No code change proposed.')


if v:
    if s in GOOD:
        st.success(status(s))

    elif s == 'DIAGNOSIS_NEEDS_EVIDENCE':
        st.warning(status(s, v))

        if v.get('expected_category') != v.get('actual_category'):
            a, b = st.columns(2)

            a.caption("Expected category")
            a.write(v.get('expected_category'))

            b.caption("AI category")
            b.write(v.get('actual_category'))

        missing = v.get('missing_tools', [])

        if missing:
            st.markdown("**Missing diagnostic checks**")
            for tool in missing:
                st.write(f"- {tool}()")

        if mode in ('LIVE_CLAUDE','SMART'):
            if st.button(
                "Reinvestigate",
                type="primary",
                disabled=not authorized,
                use_container_width=True
            ):
                investigate(i, feedback=v)
        else:
            st.caption("Select Live Claude to reinvestigate.")

    else:
        st.warning(status(s, v))
    if v.get('before') and v.get('after'):
        a,b=st.columns(2)
        for col,k,label in [(a,'before','Before'),(b,'after','After')]: col.metric(label,f"{v[k]['passed']}/{v[k]['tests']}")
    elif s.startswith('DIAGNOSIS'): st.caption('Diagnosis only. No recovery executed.')
    with st.expander('Validation details'):
        st.write('Reviewer: '+str(v.get('reviewer','—'))); st.write(v.get('notes','')); st.json(v)
    if s in GOOD: st.button('Next open incident',type='primary',use_container_width=True,on_click=next_pending,args=(rows,))
    elif s=='VALIDATION_FAILED' and mode in ('LIVE_CLAUDE','SMART'):
        if st.button('Reinvestigate failed tests',type='primary',disabled=not authorized): investigate(i,feedback=v)

# A new candidate must be reviewed against its exact saved hash.
if s != 'DIAGNOSIS_NEEDS_EVIDENCE' and (not v or s not in GOOD):
    st.subheader('Submit validation')
    digest=file_hash(w.report_path(i)); choices=['REJECT']+(['APPROVE_TEST'] if c['patch'] and r.get('patches') else ['ACCEPT_DIAGNOSIS'] if not c['patch'] and not r.get('patches') else [])
    names={'REJECT':'Reject','APPROVE_TEST':'Approve & run tests','ACCEPT_DIAGNOSIS':'Accept diagnosis'}
    with st.form('wb_review_'+digest):
        a,b=st.columns(2); reviewer=a.text_input('Reviewer'); decision=b.selectbox('Decision',[None]+choices,format_func=lambda x:names.get(x,'Choose a decision'))
        notes=st.text_area('Review notes',height=85)
        isolated=st.checkbox('I reviewed the patch and will test only in a disposable offline environment.') if 'APPROVE_TEST' in choices else False
        confirmed=st.checkbox('I confirm this review decision.')
        submit=st.form_submit_button('Submit validation',type='primary',use_container_width=True)
    if submit:
        if not reviewer.strip() or not notes.strip() or not decision or not confirmed: st.error('Complete the reviewer, decision, notes and confirmation.')
        elif decision=='APPROVE_TEST' and not isolated: st.error('A disposable offline test environment is required.')
        else:
            try:
                with st.spinner('Validating…'): result=_wb_activity_ui.run_review(w.submit_review, i,reviewer,notes,decision,digest,isolated)
                notify('success' if result['status'] in GOOD else 'warning',status(result['status'])); st.rerun()
            except Exception as exc: st.error(str(exc))
with st.expander('More actions & downloads'):
    st.download_button('RCA report (JSON)',as_json(r),file_name=i['project_id']+'_rca.json',mime='application/json')
    if v: st.download_button('Validation (JSON)',as_json(v),file_name=i['project_id']+'_validation.json',mime='application/json')
    regenerate=st.checkbox('Replace current candidate (previous validation archived)',key='wb_regen_'+iid)
    if st.button('Regenerate investigation',disabled=not regenerate or not authorized): investigate(i)
